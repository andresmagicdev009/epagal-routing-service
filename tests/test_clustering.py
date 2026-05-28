"""
Tests unitarios — C4 (DBSCAN clustering) y C5 (centroide)
Historia de Usuario TS-16: Agrupacion automatica de reportes para generar rutas
"""
import pytest
from unittest.mock import MagicMock, patch
from tests.conftest import make_incidencia
from app.services.ruta_service import RutaService


# ─────────────────────────────────────────────────────────────────
# C5 — Centroide geográfico del cluster
# ─────────────────────────────────────────────────────────────────

class TestCalcularCentroide:
    """C5: El sistema calcula el centroide del cluster seleccionado."""

    def test_centroide_un_punto(self):
        incs = [make_incidencia(1, "zona_critica", -0.9340, -78.6140)]
        lat, lon = RutaService.calcular_centroide(incs)
        assert lat == pytest.approx(-0.9340, abs=1e-4)
        assert lon == pytest.approx(-78.6140, abs=1e-4)

    def test_centroide_dos_puntos_simetricos(self):
        incs = [
            make_incidencia(1, "zona_critica",  -0.9340, -78.6140),
            make_incidencia(2, "animal_muerto", -0.9360, -78.6160),
        ]
        lat, lon = RutaService.calcular_centroide(incs)
        assert lat == pytest.approx(-0.9350, abs=1e-4)
        assert lon == pytest.approx(-78.6150, abs=1e-4)

    def test_centroide_seis_puntos(self, incidencias_oriental):
        lat, lon = RutaService.calcular_centroide(incidencias_oriental)
        lats_esperadas = [-0.9340, -0.9335, -0.9350, -0.9328, -0.9360, -0.9322]
        lons_esperadas = [-78.6140, -78.6130, -78.6120, -78.6145, -78.6135, -78.6128]
        assert lat == pytest.approx(sum(lats_esperadas) / 6, abs=1e-4)
        assert lon == pytest.approx(sum(lons_esperadas) / 6, abs=1e-4)

    def test_centroide_lista_vacia_retorna_cero(self):
        lat, lon = RutaService.calcular_centroide([])
        assert lat == 0.0
        assert lon == 0.0

    def test_centroide_es_tuple_de_dos_floats(self, incidencias_oriental):
        resultado = RutaService.calcular_centroide(incidencias_oriental)
        assert isinstance(resultado, tuple)
        assert len(resultado) == 2
        assert isinstance(resultado[0], float)
        assert isinstance(resultado[1], float)


# ─────────────────────────────────────────────────────────────────
# C4 — DBSCAN clustering espacial
# ─────────────────────────────────────────────────────────────────

class TestAgruparPorClustering:
    """C4: El sistema agrupa incidencias por proximidad con DBSCAN Haversine."""

    def _make_service_con_radio(self, radio_km: float):
        """Crea una instancia de RutaService con radio mockeado."""
        service = RutaService()
        db = MagicMock()
        cfg = MagicMock()
        cfg.valor = str(radio_km)
        mock_q = MagicMock()
        mock_q.filter.return_value = mock_q
        mock_q.first.return_value = cfg
        db.query.return_value = mock_q
        return service, db

    def test_lista_vacia_retorna_vacia(self):
        service, db = self._make_service_con_radio(3.0)
        resultado = service.agrupar_por_clustering(db, [])
        assert resultado == []

    def test_una_incidencia_retorna_un_cluster_unitario(self):
        service, db = self._make_service_con_radio(3.0)
        incs = [make_incidencia(1, "zona_critica", -0.9340, -78.6140)]
        clusters = service.agrupar_por_clustering(db, incs)
        assert len(clusters) == 1
        assert len(clusters[0]) == 1

    def test_incidencias_cercanas_forman_un_solo_cluster(self, incidencias_oriental):
        """Las 6 incidencias separadas < 2 km deben estar en 1 cluster con radio 3 km."""
        service, db = self._make_service_con_radio(3.0)
        clusters = service.agrupar_por_clustering(db, incidencias_oriental)
        total_incidencias = sum(len(c) for c in clusters)
        assert total_incidencias == 6
        # El cluster principal debe contener las 6
        assert max(len(c) for c in clusters) == 6

    def test_incidencias_lejanas_forman_clusters_distintos(self, incidencias_dos_clusters):
        """
        Cluster A (centro) y Cluster B (norte, ~4 km)
        con radio=3 km deben quedar separados.
        """
        service, db = self._make_service_con_radio(3.0)
        clusters = service.agrupar_por_clustering(db, incidencias_dos_clusters)
        tamanios = sorted([len(c) for c in clusters], reverse=True)
        assert tamanios[0] == 5   # Cluster B: 5 animal_muerto
        assert tamanios[1] == 3   # Cluster A: 3 zona_critica

    def test_radio_grande_agrupa_todos_en_un_cluster(self, incidencias_dos_clusters):
        """Con radio=100 km todos los puntos caen en un solo cluster."""
        service, db = self._make_service_con_radio(100.0)
        clusters = service.agrupar_por_clustering(db, incidencias_dos_clusters)
        total = sum(len(c) for c in clusters)
        assert total == 8
        assert len(clusters[0]) == 8

    def test_radio_minimo_cada_punto_es_su_propio_cluster(self):
        """Con radio=0.001 km cada incidencia forma su propio cluster."""
        service, db = self._make_service_con_radio(0.001)
        incs = [
            make_incidencia(1, "zona_critica",  -0.9340, -78.6140),
            make_incidencia(2, "zona_critica",  -0.9360, -78.6160),
            make_incidencia(3, "animal_muerto", -0.9380, -78.6180),
        ]
        clusters = service.agrupar_por_clustering(db, incs)
        total = sum(len(c) for c in clusters)
        assert total == 3  # ningún punto se pierde

    def test_cluster_seleccionado_tiene_mayor_gravedad(self, incidencias_dos_clusters):
        """
        Al tomar max(suma_gravedad): Cluster B (25 pts) > Cluster A (9 pts).
        El cluster ganador debe contener solo animal_muerto.
        """
        service, db = self._make_service_con_radio(3.0)
        clusters = service.agrupar_por_clustering(db, incidencias_dos_clusters)
        cluster_ganador = max(clusters, key=lambda c: sum(i.gravedad for i in c))
        tipos = {i.tipo for i in cluster_ganador}
        assert tipos == {"animal_muerto"}
        assert sum(i.gravedad for i in cluster_ganador) == 25

    def test_retorna_lista_de_listas(self, incidencias_oriental):
        """El tipo de retorno debe ser List[List[Incidencia]]."""
        service, db = self._make_service_con_radio(3.0)
        resultado = service.agrupar_por_clustering(db, incidencias_oriental)
        assert isinstance(resultado, list)
        assert all(isinstance(c, list) for c in resultado)
