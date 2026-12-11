"""Postproceso reproducible: regenera verificaciones, tablas y figuras desde los CSV.

No contiene valores pegados a mano: todo proviene de
  salidas/apdl_*/resultados_apdl.json      (caso APDL M1)
  salidas/convergencia_*/resultados.csv    (M1, M2, M3 con datos base)
  salidas/parametrico_*/resultados.csv     (barrido 3x3 en la malla elegida)
  datos/modelo.json                        (entradas)
y de la referencia analitica src/referencia.py (identificada como 'analitica').
Por defecto usa la ejecucion mas reciente de cada tipo; puede fijarse con argumentos.

Uso: python src/postproceso.py [--apdl RUTA] [--conv RUTA] [--param RUTA]
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from referencia import referencia, flecha_corte_aprox

ROOT = Path(__file__).resolve().parents[1]
SAL = ROOT / 'salidas'
FIG = ROOT / 'informe' / 'figures'
GEN = ROOT / 'informe' / 'generado'

# Criterios docentes del estudio (umbrales del ejercicio, no normativos)
TOL_EQ = 0.1          # % desequilibrio vertical (referencia cero -> tolerancia absoluta)
TOL_U = 2.0           # % cambio M2->M3 de |uy|
TOL_S = 5.0           # % cambio M2->M3 de cada tension
TOL_EQUIV = 1e-4      # % diferencia APDL vs PyMAPDL en M1 (mismas entradas)
TOL_LIN = 1e-2        # % desviacion del escalamiento lineal con q a Ec fijo
TOL_RES = 1e-6        # N, resultante nodal aplicada vs -qL

VARS = [('u_c_mm', 'mm', 'UMID'), ('RAy_N', 'N', 'RAY'), ('RBy_N', 'N', 'RBY'),
        ('sx_m_MPa', 'MPa', 'SXM'), ('sx_c_MPa', 'MPa', 'SXC')]


def ultima(patron, archivo):
    runs = sorted(SAL.glob(patron))
    runs = [r for r in runs if (r / archivo).exists()]
    if not runs:
        raise SystemExit(f'No hay ejecuciones {patron} con {archivo}. Ejecute el estudio primero.')
    return runs[-1]


def leer_csv(path):
    filas = list(csv.DictReader(path.open(encoding='utf-8')))
    num = ['q_N_mm', 'Ec_MPa', 'nelem', 'nnodos', 'Fapl_N', 'u_c_mm', 'RAy_N', 'RBy_N',
           'sx_m_MPa', 'sx_c_MPa', 'u_rel_mm', 'tiempo_s']
    for f in filas:
        for k in num:
            if f.get(k) not in (None, ''):
                f[k] = float(f[k])
    return filas


def cambio(q_fina, q_previa):
    """c_Q = 100 |Q_fina - Q_previa| / |Q_fina|."""
    return 100.0 * abs(q_fina - q_previa) / abs(q_fina)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apdl'); ap.add_argument('--conv'); ap.add_argument('--param')
    a = ap.parse_args()
    run_apdl = Path(a.apdl) if a.apdl else ultima('apdl_*', 'resultados_apdl.json')
    run_conv = Path(a.conv) if a.conv else ultima('convergencia_*', 'resultados.csv')
    run_par = Path(a.param) if a.param else ultima('parametrico_*', 'resultados.csv')
    p = json.loads((ROOT / 'datos/modelo.json').read_text(encoding='utf-8'))
    L = p['L_mm']
    apdl = json.loads((run_apdl / 'resultados_apdl.json').read_text(encoding='utf-8'))
    conv_all = leer_csv(run_conv / 'resultados.csv')
    par_all = leer_csv(run_par / 'resultados.csv')
    # Los casos fallidos se conservan en el registro pero se excluyen de graficos/conclusiones.
    conv = {f['malla']: f for f in conv_all if f['estado'] == 'ok'}
    par = [f for f in par_all if f['estado'] == 'ok']
    fallidos = [f['caso'] + ': ' + f['error'] for f in conv_all + par_all if f['estado'] != 'ok']
    filas = []

    def fila(caso, prueba, valor, ref, tol, unidad, cumple, obs=''):
        filas.append(dict(caso=caso, prueba=prueba, valor=f'{valor:.10g}' if isinstance(valor, float) else valor,
                          referencia=f'{ref:.10g}' if isinstance(ref, float) else ref,
                          tolerancia=tol, unidad=unidad, cumple=cumple, observacion=obs))

    si = lambda c: 'si' if c else 'no'

    # 1) Resultante y equilibrio en cada caso ejecutado (convergencia + barrido)
    for f in list(conv.values()) + par:
        qL = f['q_N_mm'] * L
        fila(f['caso'], 'resultante_nodal', f['Fapl_N'], -qL, TOL_RES, 'N',
             si(abs(f['Fapl_N'] + qL) <= TOL_RES), 'leida en MAPDL con *GET,NODE,n,F,FY')
        eR = 100 * abs(f['RAy_N'] + f['RBy_N'] - qL) / abs(qL)
        fila(f['caso'], 'equilibrio_eR', eR, 0.0, TOL_EQ, '%', si(eR <= TOL_EQ),
             'tolerancia absoluta (referencia cero)')
        sim = 100 * abs(f['RAy_N'] - f['RBy_N']) / (qL / 2)
        fila(f['caso'], 'simetria_reacciones', sim, 0.0, TOL_EQ, '%', si(sim <= TOL_EQ),
             'prueba adicional: problema simetrico en y')

    # 2) Equivalencia APDL vs PyMAPDL en M1
    m1 = conv['M1']
    for k, u, kap in VARS:
        d = cambio(apdl[kap], m1[k])
        fila('CONV_M1', 'APDL_vs_PyMAPDL_' + k, d, 0.0, TOL_EQUIV, '%', si(d <= TOL_EQUIV),
             f'PyMAPDL={m1[k]:.6g} {u}; APDL={apdl[kap]:.6g} {u}')
    fila('CONV_M1', 'APDL_vs_PyMAPDL_resultante', apdl['FTOT'], m1['Fapl_N'], TOL_RES, 'N',
         si(abs(apdl['FTOT'] - m1['Fapl_N']) <= TOL_RES), f"NEL={apdl['NEL']:.0f}; NND={apdl['NND']:.0f}")

    # 3) Cambios entre mallas sucesivas
    crit = {'u_c_mm': TOL_U, 'sx_m_MPa': TOL_S, 'sx_c_MPa': TOL_S, 'u_rel_mm': None}
    cambios = {}
    for k, tol in crit.items():
        c12 = cambio(conv['M2'][k], conv['M1'][k]); c23 = cambio(conv['M3'][k], conv['M2'][k])
        cambios[k] = (c12, c23)
        fila('M1->M2', 'cambio_' + k, c12, 0.0, '', '%', 'informativo', 'c=100|Qfina-Qprevia|/|Qfina|')
        if tol is None:
            fila('M2->M3', 'cambio_' + k, c23, 0.0, '', '%', 'informativo', 'diagnostico sin criterio docente')
        else:
            fila('M2->M3', 'cambio_' + k, c23, 0.0, tol, '%', si(c23 <= tol), 'criterio docente del estudio')

    # 4) Escalamiento lineal con q a Ec fijo, y efecto de Ec a q fijo
    qs = sorted({f['q_N_mm'] for f in par}); ecs = sorted({f['Ec_MPa'] for f in par})
    idx = {(f['q_N_mm'], f['Ec_MPa']): f for f in par}
    for ec in ecs:
        base = idx.get((qs[0], ec))
        for q in qs[1:]:
            f = idx.get((q, ec))
            if not (base and f):
                continue
            for k in ['u_c_mm', 'sx_m_MPa', 'sx_c_MPa']:
                dev = 100 * abs((f[k] / base[k]) / (q / qs[0]) - 1)
                fila(f['caso'], f'lineal_q_{k}', dev, 0.0, TOL_LIN, '%', si(dev <= TOL_LIN),
                     f'Q(q={q:g})/Q(q={qs[0]:g}) frente a {q/qs[0]:.4g}; Ec={ec:g} MPa')
    for q in qs:
        us = [abs(idx[(q, ec)]['u_c_mm']) for ec in ecs if (q, ec) in idx]
        fila(f'q={q:g}', 'monotonia_Ec_u', us[-1] / us[0], 1.0, '', '-',
             si(all(x > y for x, y in zip(us, us[1:]))),
             '|u| debe disminuir al aumentar Ec (cociente Ec max/min < 1)')

    # 5) Discrepancia con Euler-Bernoulli (referencia analitica, sin imponer umbral)
    ref_rows = []
    for f in list(conv.values()) + par:
        r = referencia(p, f['q_N_mm'], f['Ec_MPa'])
        us = flecha_corte_aprox(p, f['q_N_mm'], f['Ec_MPa'])
        ref_rows.append(dict(caso=f['caso'], origen='analitica', q_N_mm=f['q_N_mm'], Ec_MPa=f['Ec_MPa'],
                             ybar_mm=r['ybar_mm'], D_N_mm2=r['D_N_mm2'], flecha_EB_mm=r['flecha_mm'],
                             flecha_corte_aprox_mm=us, RAy_N=r['RAy_N'], RBy_N=r['RBy_N'],
                             sx_m_MPa=r['sx_m_MPa'], sx_c_MPa=r['sx_c_MPa']))
        for k, kr, u in [('u_c_mm', 'flecha_mm', 'mm'), ('sx_m_MPa', 'sx_m_MPa', 'MPa'),
                         ('sx_c_MPa', 'sx_c_MPa', 'MPa')]:
            fe = abs(f[k]) if k == 'u_c_mm' else f[k]
            d = 100 * (abs(fe) - abs(r[kr])) / abs(r[kr])
            fila(f['caso'], 'MEF_vs_EB_' + k, fe, r[kr], '', u, 'informativo',
                 f'diferencia {d:+.2f} %; referencia analitica Euler-Bernoulli, no resultado del motor')
        d = 100 * (abs(f['u_rel_mm']) - (r['flecha_mm'] + us)) / (r['flecha_mm'] + us)
        fila(f['caso'], 'MEF_urel_vs_EB+corte', abs(f['u_rel_mm']), r['flecha_mm'] + us, '', 'mm', 'informativo',
             f'diferencia {d:+.2f} %; flecha relativa sobre la interfaz vs EB + corte aproximado (kappa=5/6)')

    SAL.mkdir(exist_ok=True)
    cols = ['caso', 'prueba', 'valor', 'referencia', 'tolerancia', 'unidad', 'cumple', 'observacion']
    with (SAL / 'verificacion.csv').open('w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(filas)
    with (SAL / 'referencia_analitica.csv').open('w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(ref_rows[0])); w.writeheader(); w.writerows(ref_rows)

    # Tabla de convergencia (CSV)
    r0 = referencia(p, p['q_N_mm'], p['Ec_MPa']); us0 = flecha_corte_aprox(p, p['q_N_mm'], p['Ec_MPa'])
    tab = []
    for mname in ['M1', 'M2', 'M3']:
        f = conv[mname]; qL = f['q_N_mm'] * L
        tab.append(dict(malla=mname, nelem=int(f['nelem']), nnodos=int(f['nnodos']), u_c_mm=f['u_c_mm'],
                        u_rel_mm=f['u_rel_mm'], sx_m_MPa=f['sx_m_MPa'], sx_c_MPa=f['sx_c_MPa'],
                        eR_pct=100 * abs(f['RAy_N'] + f['RBy_N'] - qL) / qL, tiempo_s=f['tiempo_s']))
    with (SAL / 'tabla_convergencia.csv').open('w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(tab[0])); w.writeheader(); w.writerows(tab)

    # ---------- Salidas para LaTeX (generadas, no editar a mano) ----------
    GEN.mkdir(parents=True, exist_ok=True); FIG.mkdir(parents=True, exist_ok=True)
    n_ok = sum(1 for x in filas if x['cumple'] == 'si'); n_no = sum(1 for x in filas if x['cumple'] == 'no')
    eq_max = max(float(x['valor']) for x in filas if x['prueba'] == 'equilibrio_eR')
    equiv_max = max(float(x['valor']) for x in filas if x['prueba'].startswith('APDL_vs_PyMAPDL_') and x['unidad'] == '%')
    lin_max = max(float(x['valor']) for x in filas if x['prueba'].startswith('lineal_q_'))
    m2, m3 = conv['M2'], conv['M3']
    malla_sel = par_all[0]['malla'] if par_all else '?'
    eb_u3 = 100 * (abs(m3['u_c_mm']) - r0['flecha_mm']) / r0['flecha_mm']
    eb_urel3 = 100 * (abs(m3['u_rel_mm']) - (r0['flecha_mm'] + us0)) / (r0['flecha_mm'] + us0)
    sens = {}
    for k in ['u_c_mm', 'sx_c_MPa', 'sx_m_MPa']:
        a_, b_ = idx[(qs[1], ecs[0])][k], idx[(qs[1], ecs[-1])][k]
        sens[k] = 100 * (abs(b_) - abs(a_)) / abs(a_)
    eb_par = [100 * (abs(f['u_c_mm']) - referencia(p, f['q_N_mm'], f['Ec_MPa'])['flecha_mm'])
              / referencia(p, f['q_N_mm'], f['Ec_MPa'])['flecha_mm'] for f in par]
    v = {
        'ybar': f"{r0['ybar_mm']:.1f}", 'Dsec': f"{r0['D_N_mm2']/1e12:.2f}", 'uEB': f"{r0['flecha_mm']:.4f}",
        'ucorte': f"{us0:.4f}", 'sxmEB': f"{r0['sx_m_MPa']:.4f}", 'sxcEB': f"{r0['sx_c_MPa']:.4f}",
        'uApdl': f"{apdl['UMID']:.4f}", 'uMuno': f"{m1['u_c_mm']:.4f}", 'uMtres': f"{m3['u_c_mm']:.4f}",
        'urelMtres': f"{m3['u_rel_mm']:.4f}",
        'cUdos': f"{cambios['u_c_mm'][1]:.2f}", 'cUuno': f"{cambios['u_c_mm'][0]:.2f}",
        'cSmdos': f"{cambios['sx_m_MPa'][1]:.3f}", 'cScdos': f"{cambios['sx_c_MPa'][1]:.3f}",
        'cRELdos': f"{cambios['u_rel_mm'][1]:.3f}", 'cRELuno': f"{cambios['u_rel_mm'][0]:.3f}",
        'eqMax': f"{eq_max:.1e}", 'equivMax': f"{equiv_max:.1e}", 'linMax': f"{lin_max:.1e}",
        'ebUtres': f"{eb_u3:+.2f}", 'ebURELtres': f"{eb_urel3:+.2f}",
        'ebParMin': f"{min(eb_par):+.2f}", 'ebParMax': f"{max(eb_par):+.2f}",
        'pctCorte': f"{100 * us0 / r0['flecha_mm']:.1f}",
        'ebSmax': f"{max(100 * abs(abs(m3[k]) - abs(r0[k])) / abs(r0[k]) for k in ['sx_m_MPa', 'sx_c_MPa']):.2f}",
        'mallaSel': malla_sel, 'nPruebas': str(len(filas)), 'nCumple': str(n_ok), 'nNoCumple': str(n_no),
        'nFallidos': str(len(fallidos)), 'nCasosPar': str(len(par_all)),
        'sensU': f"{sens['u_c_mm']:+.1f}", 'sensSc': f"{sens['sx_c_MPa']:+.1f}", 'sensSm': f"{sens['sx_m_MPa']:+.1f}",
        'tMdos': f"{m2['tiempo_s']:.1f}", 'tMtres': f"{m3['tiempo_s']:.1f}",
        'runApdl': run_apdl.name.replace('_', r'\_'), 'runConv': run_conv.name.replace('_', r'\_'),
        'runPar': run_par.name.replace('_', r'\_'),
    }
    with (GEN / 'valores.tex').open('w', encoding='utf-8') as fh:
        fh.write('% Generado por src/postproceso.py. No editar a mano.\n')
        for k, val in v.items():
            fh.write(f'\\newcommand{{\\val{k}}}{{{val}}}\n')

    # Tabla LaTeX: tres mallas + APDL + referencia analitica
    def lin(nombre, ne, u, ur, sm, sc, eR, c):
        return f'{nombre} & {ne} & {u} & {ur} & {sm} & {sc} & {eR} & {c} \\\\\n'
    with (GEN / 'tabla_verificacion.tex').open('w', encoding='utf-8') as fh:
        fh.write('% Generado por src/postproceso.py. No editar a mano.\n')
        fh.write('\\begin{tabular}{lrrrrrrl}\n\\toprule\n')
        fh.write('Caso & Elem. & $u_c$ [mm] & $u_{rel}$ [mm] & $\\sigma_{x,m}$ [MPa] & $\\sigma_{x,c}$ [MPa] & $e_R$ [\\%] & cambio [\\%] \\\\\n\\midrule\n')
        fh.write(lin('APDL M1', f"{apdl['NEL']:.0f}", f"{apdl['UMID']:.4f}", '--', f"{apdl['SXM']:.4f}",
                     f"{apdl['SXC']:.4f}", f"{100*abs(apdl['RAY']+apdl['RBY']-p['q_N_mm']*L)/(p['q_N_mm']*L):.1e}", '--'))
        for t in tab:
            if t['malla'] == 'M1':
                c = '--'
            else:
                prev = 'M1' if t['malla'] == 'M2' else 'M2'
                c = '/'.join(f"{cambio(conv[t['malla']][k], conv[prev][k]):.2f}" for k in ['u_c_mm', 'sx_m_MPa', 'sx_c_MPa'])
            fh.write(lin('PyMAPDL ' + t['malla'], t['nelem'], f"{t['u_c_mm']:.4f}", f"{t['u_rel_mm']:.4f}",
                         f"{t['sx_m_MPa']:.4f}", f"{t['sx_c_MPa']:.4f}", f"{t['eR_pct']:.1e}", c))
        fh.write('\\midrule\n')
        fh.write(lin('Analítica EB', '--', f"{-r0['flecha_mm']:.4f}", f"{-(r0['flecha_mm']+us0):.4f}$^\\ast$",
                     f"{r0['sx_m_MPa']:.4f}", f"{r0['sx_c_MPa']:.4f}", '0', '--'))
        fh.write('\\bottomrule\n\\end{tabular}\n')

    # ---------- Figuras ----------
    plt.rcParams.update({'font.size': 8, 'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.edgecolor': '#666666', 'axes.labelcolor': '#191919',
                         'xtick.color': '#666666', 'ytick.color': '#666666'})
    C = ['#257de0', '#f47230', '#00b894']      # orden categorico fijo
    MK = ['o', 's', '^']                       # codificacion secundaria (no solo color)
    ne = [conv[m]['nelem'] for m in ['M1', 'M2', 'M3']]

    # Convergencia: |u_c| y |u_rel| frente a numero de elementos, con referencias analiticas
    fig, ax = plt.subplots(figsize=(3.3, 2.4))
    ax.plot(ne, [abs(conv[m]['u_c_mm']) for m in ['M1', 'M2', 'M3']], color=C[0], marker=MK[0], lw=2, ms=6,
            label=r'MEF $|u_y(L/2,0)|$')
    ax.plot(ne, [abs(conv[m]['u_rel_mm']) for m in ['M1', 'M2', 'M3']], color=C[1], marker=MK[1], lw=2, ms=6,
            label=r'MEF $|u_{rel}|$ (interfaz)')
    ax.axhline(r0['flecha_mm'], color='#666666', lw=1, ls='--')
    ax.axhline(r0['flecha_mm'] + us0, color='#666666', lw=1, ls=':')
    ax.text(ne[1], r0['flecha_mm'] + 0.003, 'Euler-Bernoulli', color='#666666', fontsize=7, va='bottom', ha='center')
    ax.text(ne[1], r0['flecha_mm'] + us0 - 0.003, 'EB + corte aprox.', color='#666666', fontsize=7, va='top', ha='center')
    ax.set_ylim(r0['flecha_mm'] - 0.01, max(abs(conv[m]['u_c_mm']) for m in conv) + 0.035)
    ax.set_xscale('log'); ax.set_xticks(ne); ax.set_xticklabels([f'{m}\n{int(n)}' for m, n in zip(['M1', 'M2', 'M3'], ne)])
    ax.minorticks_off()
    ax.set_xlabel('malla / número de elementos'); ax.set_ylabel('flecha [mm]')
    ax.grid(axis='y', color='#e6e6e6', lw=0.6); ax.legend(frameon=False, fontsize=7, loc='upper left')
    fig.tight_layout(); fig.savefig(FIG / 'convergencia.pdf'); fig.savefig(FIG / 'convergencia.png', dpi=200)
    plt.close(fig)

    # Sensibilidad: |u_c| vs q para cada Ec (MEF puntos, EB lineas)
    fig, ax = plt.subplots(figsize=(3.3, 2.4))
    for i, ec in enumerate(ecs):
        pts = [(q, abs(idx[(q, ec)]['u_c_mm'])) for q in qs if (q, ec) in idx]
        ax.plot([x for x, _ in pts], [y for _, y in pts], color=C[i], marker=MK[i], lw=0, ms=6,
                label=f'MEF $E_c$={ec/1000:g} GPa')
        ax.plot(qs, [referencia(p, q, ec)['flecha_mm'] for q in qs], color=C[i], lw=1.2, ls='--')
        ax.annotate(f'{ec/1000:g} GPa', (pts[-1][0], pts[-1][1]), xytext=(4, 0), textcoords='offset points',
                    fontsize=7, color='#191919', va='center')
    ax.plot([], [], color='#666666', ls='--', lw=1.2, label='Euler-Bernoulli')
    ax.set_xlabel('q [N/mm]'); ax.set_ylabel(r'$|u_y(L/2,0)|$ [mm]'); ax.set_xticks(qs)
    ax.set_xlim(qs[0] - 0.4, qs[-1] + 1.0)
    ax.grid(axis='y', color='#e6e6e6', lw=0.6); ax.legend(frameon=False, fontsize=6.5, loc='upper left')
    fig.tight_layout(); fig.savefig(FIG / 'sensibilidad.pdf'); fig.savefig(FIG / 'sensibilidad.png', dpi=200)
    plt.close(fig)

    (SAL / 'postproceso_fuentes.json').write_text(json.dumps(dict(
        apdl=str(run_apdl.relative_to(ROOT).as_posix()), convergencia=str(run_conv.relative_to(ROOT).as_posix()),
        parametrico=str(run_par.relative_to(ROOT).as_posix()), fallidos=fallidos,
        pruebas=len(filas), cumple=n_ok, no_cumple=n_no), indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Pruebas: {len(filas)} | cumple: {n_ok} | no cumple: {n_no} | fallidos: {len(fallidos)}')
    for x in filas:
        if x['cumple'] == 'no':
            print('NO CUMPLE:', x['caso'], x['prueba'], x['valor'], x['observacion'])


if __name__ == '__main__':
    main()
