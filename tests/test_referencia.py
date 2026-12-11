"""Pruebas de la referencia analitica (independiente del solver)."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pytest
from referencia import seccion, referencia

P = json.loads((Path(__file__).resolve().parents[1] / 'datos/modelo.json').read_text())


def test_seccion_caso_base():
    s = seccion(P, 30000.0)
    assert s['ybar_mm'] == pytest.approx(250.0)
    assert s['D_N_mm2'] == pytest.approx(17e12)


def test_referencia_caso_base():
    r = referencia(P, 8.0, 30000.0)
    assert r['flecha_mm'] == pytest.approx(3.8297, abs=1e-4)
    assert r['RAy_N'] + r['RBy_N'] == pytest.approx(8.0 * 5000.0)
    assert r['sx_m_MPa'] > 0 > r['sx_c_MPa']          # madera traccionada, hormigon comprimido en y=350


def test_homogenea_recupera_viga_rectangular():
    p = dict(P, Em_MPa=20000.0)
    s = seccion(p, 20000.0)
    assert s['ybar_mm'] == pytest.approx(200.0)
    assert s['D_N_mm2'] == pytest.approx(20000.0 * 200.0 * 400.0**3 / 12.0)


def test_linealidad_y_rigidez():
    assert referencia(P, 9.6, 30000.0)['flecha_mm'] == pytest.approx(1.2 * referencia(P, 8.0, 30000.0)['flecha_mm'])
    assert referencia(P, 8.0, 36000.0)['flecha_mm'] < referencia(P, 8.0, 24000.0)['flecha_mm']
