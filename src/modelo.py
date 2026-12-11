"""Modelo a completar. Use metodos PyMAPDL en los bloques evaluados.

Correspondencia APDL (apdl/modelo_base.mac) <-> PyMAPDL (este archivo):
  Bloque 1 materiales/elemento : ET, KEYOPT, R, MP, TYPE, REAL  -> propiedades()
  Bloque 2 contorno/carga      : D, F (*DO sobre borde superior)  -> contorno_y_carga()
  Bloque 4 resultados          : *GET NODE U/RF/S con ESEL MAT    -> extraer()
La geometria (N, E) proviene de malla_2d.py, equivalente a apdl/malla_base.mac.
"""
import math
from malla_2d import crear_malla, fuerzas_superiores

# Tolerancias de las comprobaciones internas (fallar temprano, no ocultar errores)
TOL_RESULTANTE_REL = 1e-9   # resultante aplicada vs -q*L (aritmetica de punto flotante)


def propiedades(mapdl,p,Ec):
    """PLANE182, KEYOPT(1)=2, KEYOPT(3)=3, R(1)=b.
    Material 1: Em,num. Material 2: Ec,nuc. Activar TYPE,REAL.
    """
    if p['tipo'].upper()!='PLANE182':
        raise ValueError('El encargo exige PLANE182; recibido '+str(p['tipo']))
    if Ec<=0 or p['Em_MPa']<=0 or p['b_mm']<=0:
        raise ValueError('Modulos y espesor deben ser positivos (N, mm, MPa)')
    mapdl.et(1,'PLANE182')                      # ET,1,PLANE182
    mapdl.keyopt(1,1,int(p['keyopt_1']))        # KEYOPT,1,1,2  deformacion mejorada
    mapdl.keyopt(1,3,int(p['keyopt_3']))        # KEYOPT,1,3,3  tension plana con espesor
    mapdl.r(1,p['b_mm'])                        # R,1,ANCHO     espesor b=200 mm
    mapdl.mp('EX',1,p['Em_MPa'])                # MP,EX,1,EMAD  madera (isotropa efectiva)
    mapdl.mp('PRXY',1,p['num'])
    mapdl.mp('EX',2,float(Ec))                  # MP,EX,2,ECON  hormigon
    mapdl.mp('PRXY',2,p['nuc'])
    mapdl.type(1)                               # TYPE,1
    mapdl.real(1)                               # REAL,1
    # Sin DENS/ACEL: el peso propio queda desactivado por construccion.


def contorno_y_carga(mapdl,malla,q):
    """UX=UY=0 en A; UY=0 en B. Sin otras restricciones.
    Use fuerzas_superiores para una resultante -q*L. Restaure selecciones.
    """
    mapdl.allsel('ALL')
    mapdl.ddele('ALL','ALL')                    # estado limpio aunque se reutilice la base
    mapdl.fdele('ALL','ALL')
    mapdl.d(malla.apoyo_a,'UX',0)               # D,1,UX,0
    mapdl.d(malla.apoyo_a,'UY',0)               # D,1,UY,0
    mapdl.d(malla.apoyo_b,'UY',0)               # D,NROD,UY,0
    fuerzas=fuerzas_superiores(malla,q)         # q*dx interior, q*dx/2 extremos
    for nid,fy in fuerzas:
        mapdl.f(int(nid),'FY',float(fy))        # F,NID,FY,FV
    # Comprobacion 1: resultante en Python (debe ser -q*L, sin multiplicar por b).
    L=malla.dx*(len(malla.superiores)-1)
    total=sum(v for _,v in fuerzas)
    if abs(total+q*L)>TOL_RESULTANTE_REL*max(abs(q*L),1.0):
        raise ValueError(f'Resultante nodal {total} N distinta de -qL={-q*L} N')
    # Comprobacion 2: relee desde MAPDL la fuerza efectivamente aplicada (*GET,NODE,n,F,FY).
    leida=sum(mapdl.get_value('NODE',int(nid),'F','FY') for nid,_ in fuerzas)
    if abs(leida-total)>1e-6*max(abs(total),1.0):
        raise ValueError(f'Fuerza leida en MAPDL {leida} N distinta de la aplicada {total} N')
    mapdl.allsel('ALL')
    return leida


def _sx_por_material(mapdl,mat,nodo):
    """SX nodal en `nodo` promediado solo con elementos del material `mat`."""
    mapdl.esel('S','MAT','',mat)                # ESEL,S,MAT,,mat
    mapdl.nsle('S')                             # NSLE,S
    if int(mapdl.get_value('ELEM',0,'COUNT'))==0:
        raise ValueError(f'Seleccion vacia para MAT={mat}')
    if not mapdl.get_value('NODE',nodo,'NSEL')==1:
        raise ValueError(f'Nodo {nodo} no pertenece a MAT={mat}')
    sx=mapdl.get_value('NODE',nodo,'S','X')     # *GET,SX,NODE,nodo,S,X
    mapdl.allsel('ALL')
    return sx


def extraer(mapdl,malla):
    """POST1 y SET,LAST ya activos. Devuelva:
    u_c_mm, RAy_N, RBy_N, sx_m_MPa, sx_c_MPa.
    Consulte las tensiones S,X en (L/2,hm/2) y (L/2,hm+hc/2), por material.
    No use tensiones maximas en apoyos como cantidad de convergencia.
    Los IDs de consulta estan en malla.consulta_u, consulta_m y consulta_c.
    Ejemplo de consulta: mapdl.get_value('NODE',malla.consulta_u,'U','Y').
    """
    mapdl.allsel('ALL')
    # Diagnostico adicional (no reemplaza u_c): flecha relativa sobre la interfaz y=hm,
    # u(L/2,hm) - [u(0,hm)+u(L,hm)]/2. Descuenta el aplastamiento local bajo los
    # apoyos puntuales para separar ese efecto del corte y de la discretizacion.
    xy=malla.nodos[:,1:]; hm=2.0*xy[malla.consulta_m-1,1]; L=xy[:,0].max()
    nodo_en=lambda x,y:int(malla.nodos[(abs(xy[:,0]-x)<1e-6)&(abs(xy[:,1]-y)<1e-6),0][0])
    u_i=[mapdl.get_value('NODE',nodo_en(x,hm),'U','Y') for x in (0.0,L/2,L)]
    out=dict(
        u_rel_mm=u_i[1]-0.5*(u_i[0]+u_i[2]),
        u_c_mm=mapdl.get_value('NODE',malla.consulta_u,'U','Y'),      # UY en (L/2,0)
        RAy_N=mapdl.get_value('NODE',malla.apoyo_a,'RF','FY'),        # reaccion A
        RBy_N=mapdl.get_value('NODE',malla.apoyo_b,'RF','FY'),        # reaccion B
        sx_m_MPa=_sx_por_material(mapdl,1,malla.consulta_m),          # madera (L/2,150)
        sx_c_MPa=_sx_por_material(mapdl,2,malla.consulta_c),          # hormigon (L/2,350)
    )
    return {k:float(v) for k,v in out.items()}


def ejecutar_caso(mapdl,p,malla_data,q,Ec,log_path):
    mapdl.finish(); mapdl.clear(); mapdl.prep7()
    propiedades(mapdl,p,Ec)
    m=crear_malla(malla_data['nx'],malla_data['nym'],malla_data['nyc'],p['L_mm'],p['hm_mm'],p['hc_mm'])
    # Geometria suministrada: no modifica la definicion mecanica.
    with mapdl.non_interactive:
        for nid,x,y in m.nodos:mapdl.n(int(nid),float(x),float(y),0.)
        for eid,mat,n1,n2,n3,n4 in m.elementos:
            mapdl.mat(int(mat)); mapdl.e(int(n1),int(n2),int(n3),int(n4))
    fapl=contorno_y_carga(mapdl,m,q)
    mapdl.allsel('ALL');mapdl.finish();mapdl.slashsolu()
    mapdl.antype('STATIC');mapdl.nlgeom('OFF');mapdl.outres('ALL','ALL')
    response=mapdl.solve()
    log_path.write_text(str(response),encoding='utf-8')
    mapdl.finish();mapdl.post1();mapdl.set('LAST');mapdl.rsys(0);mapdl.allsel('ALL')
    out=extraer(mapdl,m)
    for key in ['u_c_mm','RAy_N','RBy_N','sx_m_MPa','sx_c_MPa']:
        if key not in out or not math.isfinite(float(out[key])):
            raise ValueError('Salida ausente/no finita: '+key)
    mapdl.allsel('ALL');mapdl.finish()
    return dict(out,nelem=len(m.elementos),nnodos=len(m.nodos),Fapl_N=fapl)
