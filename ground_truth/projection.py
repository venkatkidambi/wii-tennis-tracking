"""M3 calibrated camera transform, used only during offline evaluation."""
def transform(m, xyz):
    x, y, z = xyz
    return tuple(m[i]*x + m[i+1]*y + m[i+2]*z + m[i+3] for i in (0, 4, 8))


def project(camera, xyz):
    m, p, (left, top, width, height, _, _) = camera
    x, y, z = transform(m, xyz)
    if z >= 0:
        return None, None, False
    nx, ny = (p[0]*x + p[2]*z)/-z, (p[5]*y + p[6]*z)/-z
    nz = (p[10]*z + p[11])/-z
    # GX 7/12 sample location, top-left pixel center (0,0). 1x uncropped XFB.
    u = left + width*(1+nx)/2 - 7/12
    v = top + height*(1-ny)/2 - 7/12
    return u, v, abs(nx) <= 1 and abs(ny) <= 1 and -1 <= nz <= 0
