"""Positions of the removable cable. Millimetres, circular bends as in the CAD data."""
from math import acos,tan,sqrt,dist
def length(pts):
    total=sum(dist(a,b) for a,b in zip(pts,pts[1:]))
    for a,b,c,r in zip(pts,pts[1:],pts[2:],(7,9,9,9)):
        theta=acos(max(-1,min(1,sum((y-x)*(z-y) for x,y,z in zip(a,b,c))/(dist(a,b)*dist(b,c)))))
        total+=r*(theta-2*tan(.5*theta))
    return total

def controls(opening,key,t):
    x={'lift_78':13*t,'release_plug':13+2*t,'stow_plug':13*(1-t)}[key]
    i=min(14,int(x))
    p=[[a+(b-a)*(x-i) for a,b in zip(l,r)] for l,r in zip(opening[i]['polyline'],opening[i+1]['polyline'])]
    if key=='stow_plug':
        # The upper half stays parked. Keep the 4 mm gap until the lower half clears it.
        u=min(1,t*3)
        p[0][1]+=4*(1-u*u*(3-2*u))
    # Preserve slack by solving the width of the service loop.
    lo,hi=1.,44.
    for _ in range(35):
        width=(lo+hi)*.5
        p[2][0]=p[3][0]=2-width
        if length(p)>opening[0]['route_length']:hi=width
        else:lo=width
    return p
