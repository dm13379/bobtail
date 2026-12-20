"""奇模半截面静电能量法。单位 µm，电位 ±1 V，依赖 NumPy / SciPy。"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


def mesh(breaks, step):
    return np.concatenate([np.linspace(a, b, int(np.ceil((b-a)/step)), endpoint=False)
                           for a, b in zip(breaks, breaks[1:])] + [[breaks[-1]]])


def impedance(width, gap, step, copper):
    h, mask, cap, taper = 210.4, 30.48, 15.24, 17.78
    a, b = gap/2, gap/2 + width
    x = np.r_[mesh([0, a, b, b+200], step), b+200+np.geomspace(step, 3000, 60)]
    y = np.r_[mesh([-h, 0, mask, copper, copper+cap, 250], step),
              250+np.geomspace(step, 3000, 60)]
    X, Y = np.meshgrid(x, y)
    inset = taper * Y / (2*copper)
    trace = (Y >= 0) & (Y <= copper) & (X >= a+inset) & (X <= b-inset)
    unknown = ~((X == 0) | (Y == -h) | trace)
    xc, yc = np.meshgrid((x[1:]+x[:-1])/2, (y[1:]+y[:-1])/2)
    er = np.where(yc < 0, 4.6, np.where((yc < mask) |
                 ((xc >= a) & (xc <= b) & (yc < copper+cap)), 3.8, 1))
    aspect = np.diff(y)[:, None] / np.diff(x)
    nodes = np.arange(X.size).reshape(X.shape)
    edges = np.vstack([np.column_stack([u.ravel(), v.ravel()]) for u, v in (
        (nodes[:, :-1], nodes[:, 1:]), (nodes[:-1], nodes[1:]))])
    d = coo_matrix((np.tile([1., -1.], len(edges)),
                    (np.repeat(np.arange(len(edges)), 2), edges.ravel()))).tocsr()

    def capacitance(e):
        hor = np.pad(aspect*e, ((1, 1), (0, 0)))
        vert = np.pad(e/aspect, ((0, 0), (1, 1)))
        w = np.r_[(hor[1:]+hor[:-1]).ravel(), (vert[:, 1:]+vert[:, :-1]).ravel()]/2
        stiffness = d.T @ d.multiply(w[:, None])
        v = trace.ravel().astype(float)
        i = unknown.ravel()
        v[i] = spsolve(stiffness[i][:, i], -(stiffness @ v)[i])
        return 8.8541878128e-12 * (v @ (stiffness @ v))

    return 2 / (299792458 * np.sqrt(capacitance(er)*capacitance(1)))


if __name__ == "__main__":
    for thickness in [35, 40.64]:
        for spacing in [5, 2.5]:
            print(thickness, spacing, impedance(210, 127, spacing, thickness))
