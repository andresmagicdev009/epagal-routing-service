"""
Tests unitarios — Validaciones Pydantic de IncidenciaCreate
Historia de Usuario TS-16: Agrupacion automatica de reportes para generar rutas
"""
import pytest
from pydantic import ValidationError
from app.schemas.incidencias import IncidenciaCreate, TipoIncidencia


BASE_VALIDO = {
    "tipo": "zona_critica",
    "descripcion": "Descripcion valida con mas de diez caracteres",
    "foto_url": "/fotos_incidencias/test.jpg",
    "lat": -0.9340,
    "lon": -78.6140,
    "usuario_id": 1,
}


def crear(**kwargs):
    """Crea un IncidenciaCreate mezclando BASE_VALIDO con overrides."""
    return IncidenciaCreate(**{**BASE_VALIDO, **kwargs})


# ─────────────────────────────────────────────────────────────────
# Happy path
# ─────────────────────────────────────────────────────────────────

class TestIncidenciaCreateValida:

    @pytest.mark.parametrize("tipo", ["acopio", "zona_critica", "animal_muerto"])
    def test_todos_los_tipos_validos(self, tipo):
        inc = crear(tipo=tipo)
        assert inc.tipo == tipo

    def test_descripcion_exactamente_10_caracteres(self):
        inc = crear(descripcion="1234567890")
        assert len(inc.descripcion) == 10

    def test_descripcion_larga(self):
        inc = crear(descripcion="A" * 500)
        assert len(inc.descripcion) == 500

    def test_coordenadas_limite_norte(self):
        """Lat=-0.90 es el límite norte permitido."""
        inc = crear(lat=-0.90)
        assert inc.lat == pytest.approx(-0.90)

    def test_coordenadas_limite_sur(self):
        """Lat=-0.97 es el límite sur permitido."""
        inc = crear(lat=-0.97)
        assert inc.lat == pytest.approx(-0.97)

    def test_zona_determina_oriental(self):
        """lon=-78.6140 > -78.6191 → oriental."""
        inc = crear(lon=-78.6140)
        assert inc.determinar_zona() == "oriental"

    def test_zona_determina_occidental(self):
        """lon=-78.6200 <= -78.6191 → occidental."""
        inc = crear(lon=-78.6200)
        assert inc.determinar_zona() == "occidental"


# ─────────────────────────────────────────────────────────────────
# Validaciones de descripcion
# ─────────────────────────────────────────────────────────────────

class TestValidacionDescripcion:

    def test_descripcion_vacia_falla(self):
        with pytest.raises(ValidationError) as exc:
            crear(descripcion="")
        assert any(e["loc"][-1] == "descripcion" for e in exc.value.errors())

    def test_descripcion_9_caracteres_falla(self):
        with pytest.raises(ValidationError) as exc:
            crear(descripcion="123456789")  # 9 chars
        assert any(e["loc"][-1] == "descripcion" for e in exc.value.errors())

    def test_descripcion_ausente_falla(self):
        data = {k: v for k, v in BASE_VALIDO.items() if k != "descripcion"}
        with pytest.raises(ValidationError) as exc:
            IncidenciaCreate(**data)
        assert any(e["loc"][-1] == "descripcion" for e in exc.value.errors())


# ─────────────────────────────────────────────────────────────────
# Validaciones de tipo
# ─────────────────────────────────────────────────────────────────

class TestValidacionTipo:

    @pytest.mark.parametrize("tipo_invalido", [
        "bache", "inundacion", "basura", "ZONA_CRITICA", "Acopio", ""
    ])
    def test_tipo_invalido_falla(self, tipo_invalido):
        with pytest.raises(ValidationError) as exc:
            crear(tipo=tipo_invalido)
        assert any(e["loc"][-1] == "tipo" for e in exc.value.errors())

    def test_tipo_ausente_falla(self):
        data = {k: v for k, v in BASE_VALIDO.items() if k != "tipo"}
        with pytest.raises(ValidationError) as exc:
            IncidenciaCreate(**data)
        assert any(e["loc"][-1] == "tipo" for e in exc.value.errors())


# ─────────────────────────────────────────────────────────────────
# Validaciones de coordenadas (bbox Latacunga)
# ─────────────────────────────────────────────────────────────────

class TestValidacionCoordenadas:

    @pytest.mark.parametrize("lat_invalida", [-0.98, -0.89, 0.0, -2.0, -90.0])
    def test_lat_fuera_de_latacunga_falla(self, lat_invalida):
        with pytest.raises(ValidationError) as exc:
            crear(lat=lat_invalida)
        assert any(e["loc"][-1] == "lat" for e in exc.value.errors())

    @pytest.mark.parametrize("lon_invalida", [-78.66, -78.57, -79.0, 0.0])
    def test_lon_fuera_de_latacunga_falla(self, lon_invalida):
        with pytest.raises(ValidationError) as exc:
            crear(lon=lon_invalida)
        assert any(e["loc"][-1] == "lon" for e in exc.value.errors())

    def test_lat_ausente_falla(self):
        data = {k: v for k, v in BASE_VALIDO.items() if k != "lat"}
        with pytest.raises(ValidationError) as exc:
            IncidenciaCreate(**data)
        assert any(e["loc"][-1] == "lat" for e in exc.value.errors())


# ─────────────────────────────────────────────────────────────────
# Validaciones de foto_url y usuario_id
# ─────────────────────────────────────────────────────────────────

class TestValidacionCamposRequeridos:

    def test_foto_url_ausente_falla(self):
        data = {k: v for k, v in BASE_VALIDO.items() if k != "foto_url"}
        with pytest.raises(ValidationError) as exc:
            IncidenciaCreate(**data)
        assert any(e["loc"][-1] == "foto_url" for e in exc.value.errors())

    def test_usuario_id_ausente_falla(self):
        data = {k: v for k, v in BASE_VALIDO.items() if k != "usuario_id"}
        with pytest.raises(ValidationError) as exc:
            IncidenciaCreate(**data)
        assert any(e["loc"][-1] == "usuario_id" for e in exc.value.errors())

    def test_usuario_id_cero_es_valido(self):
        """El schema acepta usuario_id=0 (no tiene validacion gt=0)."""
        inc = crear(usuario_id=0)
        assert inc.usuario_id == 0
