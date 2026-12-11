"""Referencia Euler-Bernoulli, independiente del solver; unidades N-mm-MPa.

Se modela la seccion bicapa de ancho comun b con union perfecta (seccion
transformada / rigidez ponderada por E). Las hipotesis de viga (secciones
planas, sin deformacion por corte, apoyos ideales en el eje) NO son las del
continuo 2D en tension plana resuelto con PLANE182: la diferencia entre ambos
es una discrepancia de idealizacion, no solo un error de discretizacion.
"""


def _capas(p, Ec):
    """Lista de capas (E, A, I_propia, y_centroide) con ancho comun b."""
    b, hm, hc = p['b_mm'], p['hm_mm'], p['hc_mm']
    return [
        (p['Em_MPa'], b * hm, b * hm**3 / 12.0, hm / 2.0),          # madera
        (float(Ec), b * hc, b * hc**3 / 12.0, hm + hc / 2.0),       # hormigon
    ]


def seccion(p, Ec):
    """Devuelva ybar_mm y D_N_mm2 usando ambas capas de ancho b.

    ybar = sum(E_i A_i y_i) / sum(E_i A_i)   (eje neutro ponderado por E)
    D    = sum(E_i [I_i + A_i (y_i - ybar)^2])
    """
    capas = _capas(p, Ec)
    ea = sum(E * A for E, A, _, _ in capas)
    if ea <= 0:
        raise ValueError('Rigidez axial no positiva')
    ybar = sum(E * A * y for E, A, _, y in capas) / ea
    D = sum(E * (I + A * (y - ybar) ** 2) for E, A, I, y in capas)
    return dict(ybar_mm=ybar, D_N_mm2=D)


def referencia(p, q, Ec):
    """Devuelva flecha_mm (magnitud), RAy_N, RBy_N, sx_m_MPa y sx_c_MPa.
    Las tensiones corresponden a x=L/2; y=hm/2 y y=hm+hc/2.
    No use esta funcion para sustituir salidas del solver.
    """
    L, hm, hc = p['L_mm'], p['hm_mm'], p['hc_mm']
    s = seccion(p, Ec)
    ybar, D = s['ybar_mm'], s['D_N_mm2']
    M = q * L**2 / 8.0                     # momento en L/2 (positivo: fibra inferior traccionada)
    # sigma_x = -E_i * M * (y - ybar) / D   (y medido desde la fibra inferior)
    sx = lambda E, y: -E * M * (y - ybar) / D
    return dict(
        flecha_mm=5.0 * q * L**4 / (384.0 * D),
        RAy_N=q * L / 2.0,
        RBy_N=q * L / 2.0,
        sx_m_MPa=sx(p['Em_MPa'], hm / 2.0),
        sx_c_MPa=sx(float(Ec), hm + hc / 2.0),
        ybar_mm=ybar,
        D_N_mm2=D,
    )


def flecha_corte_aprox(p, q, Ec, kappa=5.0 / 6.0):
    """Estimacion aproximada (Timoshenko) del aporte de corte a la flecha en L/2.

    delta_s = q L^2 / (8 kappa sum(G_i A_i)), con G_i = E_i / (2 (1 + nu_i)).
    Solo sirve para dimensionar el orden de magnitud de la discrepancia con
    Euler-Bernoulli; kappa=5/6 de seccion rectangular homogenea es una
    aproximacion para la seccion bicapa.
    """
    b, hm, hc, L = p['b_mm'], p['hm_mm'], p['hc_mm'], p['L_mm']
    GA = (p['Em_MPa'] / (2 * (1 + p['num']))) * b * hm + (float(Ec) / (2 * (1 + p['nuc']))) * b * hc
    return q * L**2 / (8.0 * kappa * GA)


if __name__ == '__main__':
    import json
    from pathlib import Path
    p = json.loads((Path(__file__).resolve().parents[1] / 'datos/modelo.json').read_text())
    r = referencia(p, p['q_N_mm'], p['Ec_MPa'])
    r['flecha_corte_mm'] = flecha_corte_aprox(p, p['q_N_mm'], p['Ec_MPa'])
    print(json.dumps(r, indent=2))
