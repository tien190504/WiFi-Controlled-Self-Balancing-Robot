"""OpenCascade reconstruction of the Orbit 17 V2.1 default assembly, in mm.
The first 20 entries are the unchanged printed parts. No fabrication exports are touched.
"""
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.gp import gp_Ax1,gp_Ax2,gp_Trsf,gp_Dir,gp_Vec,gp_Pnt
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform,BRepBuilderAPI_MakeFace,BRepBuilderAPI_MakeEdge,BRepBuilderAPI_MakeWire
from OCP.GC import GC_MakeArcOfCircle
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse, BRepAlgoAPI_Common
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.StlAPI import StlAPI_Writer
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ColorGen
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_Reader, STEPControl_AsIs
from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound
from OCP.BRep import BRep_Builder
from OCP.IFSelect import IFSelect_RetDone
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
import math, json, sys, os, itertools, tempfile, trimesh
import numpy as np
from pathlib import Path
def vol(s):
    g=GProp_GProps()
    BRepGProp.VolumeProperties_s(s,g)
    return g.Mass()
def bounds(s):
    b=Bnd_Box()
    BRepBndLib.AddOptimal_s(s,b,False,False)
    return np.array(b.Get()).reshape(2,3)
def solid_count(s):
    it=TopExp_Explorer(s,TopAbs_SOLID)
    n=0
    while it.More():
        n+=1
        it.Next()
    return n
def peg(v):
    x,y,z,d,h=v
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,0,1)),d/2,h).Shape()
def axle(v):
    x,y,z,d,h=v
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(1,0,0)),d/2,h).Shape()
def eye(v):
    x,y,z,d,h=v
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x,y,z),gp_Dir(0,-1,0)),d/2,h).Shape()
def block(v):
    x,y,z,w,d,h=v
    return BRepPrimAPI_MakeBox(gp_Pnt(x-w/2,y-d/2,z),w,d,h).Shape()
def prism(contour,pt,vec):
    w=BRepBuilderAPI_MakeWire()
    start=pt(*contour[0])
    for v in contour[1:]+[contour[0]]:
        end=pt(*v[-2:])
        if len(v)==4:
            arc=GC_MakeArcOfCircle(start,pt(*v[:2]),end).Value()
            edge=BRepBuilderAPI_MakeEdge(arc).Edge()
        else:
            edge=BRepBuilderAPI_MakeEdge(start,end).Edge()
        w.Add(edge)
        start=end
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(w.Wire()).Face(),gp_Vec(*vec)).Shape()
def pad(v):
    x,y,z,w,d,h,r=v
    a,b,c,e=x-w/2,x+w/2,y-d/2,y+d/2
    t=r-r/math.sqrt(2)
    assert min(w,d)>2*r>0
    return prism([(b-r,c),(b-t,c+t,b,c+r),(b,e-r),(b-t,e-t,b-r,e),(a+r,e),(a+t,e-t,a,e-r),(a,c+r),(a+t,c+t,a+r,c)],lambda i,j:gp_Pnt(i,j,z),(0,0,h))
def wing(v):
    a,b,c,d,e,f,l=v
    return prism([(a,0),(b,0),(b,d),(c,d),(c,e+f),(c-f,e),(a,e)], lambda x,z:gp_Pnt(x,l/2,z),(0,-l,0))
def bay(v):
    a,b,c,d,r,l=v
    t=r-r/math.sqrt(2)
    return prism([(a,c),(b-r,c),(b-t,c+t,b,c+r),(b,d),(a,d)],lambda x,z:gp_Pnt(x,l/2,z),(0,-l,0))
def hexStock(v):
    a,b,x,l=v
    a/=2
    b/=2
    return prism([(0,-b),(a,-b/2),(a,b/2),(0,b),(-a,b/2),(-a,-b/2)],lambda i,j:gp_Pnt(x,j,-i),(l,0,0))
def movePart(s,at):
    t=gp_Trsf()
    t.SetTranslation(gp_Vec(*at))
    return BRepBuilderAPI_Transform(s,t,True).Shape()
def rotate(s,axis):
    t=gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(),gp_Dir(*axis)),math.pi)
    return BRepBuilderAPI_Transform(s,t,True).Shape()
def flipX(s): return rotate(s,(1,0,0))
def flipZ(s): return rotate(s,(0,0,1))
def subtract(s,tools):
    for t in tools:
        s=BRepAlgoAPI_Cut(s,t).Shape()
    return s
def union(v):
    s=v[0]
    for t in v[1:]:
        s=BRepAlgoAPI_Fuse(s,t).Shape()
    u=ShapeUpgrade_UnifySameDomain(s,True,True,False)
    u.Build()
    return u.Shape()



from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS
def bowl(v):
    s=pad(v[:7])
    tool=BRepFilletAPI_MakeChamfer(s)
    es=TopExp_Explorer(s,TopAbs_EDGE)
    while es.More():
        e=TopoDS.Edge_s(es.Current())
        if abs(bounds(e)[1,2]-v[2])<1e-5:
            tool.Add(v[7],e)
            break
        es.Next()
    tool.Build()
    assert tool.IsDone()
    return tool.Shape()
def spin(s,axis,deg):
    t=gp_Trsf()
    t.SetRotation(gp_Ax1(gp_Pnt(),gp_Dir(*axis)),math.radians(deg))
    return BRepBuilderAPI_Transform(s,t,True).Shape()
def faceCut(v):
    x,y,z,w,h,d,r=v
    return spin(pad([x,z,-y,w,h,d,r]),(1,0,0),90)
def gill(v):
    y,z,w,h,l,r,a=v
    s=pad([0,0,-l/2,w,h,l,r])
    s=spin(s,(0,0,1),a)
    s=spin(s,(1,0,0),90)
    s=spin(s,(0,0,1),90)
    return movePart(s,[0,y,z])
def liftFace(body,at):
    return movePart(spin(body,(1,0,0),90),at)



ESP_38 = False
LM_LED = False
USE_INSERT = False
MTS_102 = False
ENABLE_ULTRASONIC = False
ENABLE_AUDIO = False
SHOW_BOM = True


bedX = 220
bedY = 220
bedZ = 250
leanLimit = 25
floorT = 4
flange = 5
earT = 4.5
webExtra = 1
ribT = 4
kneeR = 3
plateR = 34
m3 = 3.4
insertD = 4.1
insertH = 5
footBore = (insertD if USE_INSERT else m3)
passZ = -1
cutH = floorT - 2 * passZ


motorSide = 42
motorLen = 40
jackLen = 12
jackW = 16
jackH = 9
boltPitch = 31
registerD = 22
registerFit = 0.6
shaftD = 5
shaftLen = 22
hubAcrossFlats = 12
wheelD = 80
wheelW = 26
wheelGap = 8
innerSpan = 114
halfSpan = innerSpan / 2
outsideX = halfSpan + flange
deckW = 2 * outsideX + 6
wheelX = outsideX + wheelGap
motorX = halfSpan - motorLen / 2
jackX = halfSpan - motorLen - jackLen / 2
motorAir = 4
axisH = flange + motorAir + motorSide / 2
faceDrop = motorSide / 2 + 1
faceH = axisH + faceDrop
ribGap = 1
ribY = motorSide / 2 + ribGap
faceHalf = ribY + ribT
ribRun = 30
footW = 39
footD = 80
footX = outsideX - footW / 2
fastA = outsideX - 32
fastB = outsideX - 12
fastY = footD / 2 - 7


depth1 = 170
depth2 = 176
depth3 = depth2
gap1 = 27
gap2 = 56
z1 = axisH
z2 = z1 + floorT + gap1
z3 = z2 + floorT + gap2
postD = 12
postX = outsideX - 11
postY = 51
upperY = (postY + 12 if USE_INSERT else postY)
wireW = 16
wireD = 8
wireR = 3
wireOffset = 11
wireY = 20
strapW = 6
strapD = 3
strapR = 1
strapY = 32
pcbT = 1.6
pcbRise = 6


imuW = 20.5
imuD = 15.5
imuPitch = 15.2
imuRow = 0
imuRise = 4


espW = (63 if ESP_38 else 53)
espD = (78 if ESP_38 else 66)
espPitchX = (56 if ESP_38 else 46)
espPitchY = (71 if ESP_38 else 59)
espH = 20
espInset = 9
espY = (espD - depth2) / 2 + espInset
usbW = 24
usbD = 10
driverW = 42
driverD = 42
driverPitch = 35
driverHeadroom = 25
driverX = 26
driverY = (23 if ESP_38 else 14)
buckW = (66 if LM_LED else 43)
buckD = (36 if LM_LED else 21)
buckH = (20 if LM_LED else 14)
buckPitchX = (59 if LM_LED else 37)
buckPitchY = (29 if LM_LED else 15)
buckY = (64 if LM_LED else 60)
ventLen = 25
ventD = 4
ventR = 1.7
ventPitch = 9
portX = outsideX - 8
powerX = 37
powerY = 69
busY = driverY - 8


cellCount = 3
packW = 77
packD = 61
packH = 21
packPlay = 0.7
tieX = 24
tieY = packD / 2 + 4
switchY = -61
rockW = 19
rockD = 13
toggleD = 6.2
switchBelow = 19
outletX = 0
outletY = 35


sonarW = 45
sonarH = 20
eyeD = 16
eyePitch = 26
eyeFit = 0.8
eyeLen = 13
sonarWall = 4
sonarDepth = 21
sonarFaceW = sonarW + 17
sonarFaceH = sonarH + 12
sonarAxis = 17
sonarTieX = 24
sonarScrewX = 16
sonarReach = 65
sonarScrewY = sonarReach - 12


audioExtra = 36
rearAdd = (audioExtra if ENABLE_AUDIO else 0)
speakerD = 50
speakerH = 16
speakerX = -15
speakerY = 78
grillePitch = 6
jqSide = 21
jqX = 29
jqY = 78
grilleEnd = 26
grilleMid = 36
grilleLong = 41
jqTie = 14
speakerTie = speakerD / 2 + 3


buttonH = 3
borePlay = 0.2
hexFactor = 1.15470053838
wheelBore = 6
bladeH = 10
driverCapD = 12
driverSinkW = 16
driverCapY = 13
driverSinkY = -6
bushingBossH = 2
sonarPcbZ = z1 - sonarAxis
pcbZ = z2 + floorT + pcbRise
plateZ = z3 + floorT
driverH = pcbT + driverHeadroom
mountFace = -sonarReach


skin = 2.8
bandOver = 0.5
frontY = -depth2 / 2
chinH = floorT + gap1
bodyH = floorT + gap2
chinBevel = 3
bodyBevel = 4
chinR = 32
inletStep = 6
inletWidth = 3.5
inletRadius = 1.6
inletH = 13
inletZ = floorT + gap1 / 2
gillAngle = 24
gillW = 5.2
gillR = 2.5
gillPitch = 10
gillLength = 35
gillZ = floorT + gap2 / 2
gillY = 4
rearVentZ = floorT + gap2 / 2
rearPitch = 8


faceW = 93
maskH = 42
maskR = 20
maskT = 4
maskZ = z2 + floorT + 24
maskBevel = 1
eyeX = 25
eyeWidth = 12
eyeHeight = 21
eyeRadius = 5.8
eyeLift = 3
inlayPlay = 0.25
inlayT = maskT + 0.8
portW = 27
portH = 18
portR = 6
portZ = pcbZ + 9
usbLift = portZ - maskZ
portLoosen = 0.6


lidWall = 4
lidClear = 5
lidT = 3.2
lidH = packH + lidClear + lidT
lidR = 24
lidBevel = 4
lidBayW = packW + 13
lidBayD = packD + 25
lidW = lidBayW + 24
lidD = lidBayD + 2 * lidWall
lidFast = lidBayW / 2 + 4.5
lidPitch = 7.6
lidVentW = 3.6
lidVentR = 1.7
lidVentD = 44


def baseDeck():
  outer = bowl([0, 0, 0, deckW, depth1, chinH, chinR, chinBevel])
  inner = pad([0, 0, floorT, deckW - 2 * skin, depth1 - 2 * skin, chinH, chinR - skin])
  hollow = subtract(outer, tools = [inner])
  stock = subtract(hollow, tools = [
    faceCut([-5 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 5 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([-4 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 4 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([-3 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 3 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([-2 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 2 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([-1 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 1 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([0 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 0 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([1 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 1 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([2 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 2 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([3 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 3 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([4 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 4 * 0.8, depth1 - 2 * passZ, inletRadius]),
    faceCut([5 * inletStep, depth1 / 2 - passZ, inletZ, inletWidth, inletH - 5 * 0.8, depth1 - 2 * passZ, inletRadius]),
    gill([-3 * gillPitch, inletZ, gillW, inletH, deckW - 2 * passZ, gillR, gillAngle]),
    gill([-2 * gillPitch, inletZ, gillW, inletH, deckW - 2 * passZ, gillR, gillAngle]),
    gill([-1 * gillPitch, inletZ, gillW, inletH, deckW - 2 * passZ, gillR, gillAngle]),
    gill([0 * gillPitch, inletZ, gillW, inletH, deckW - 2 * passZ, gillR, gillAngle]),
    gill([1 * gillPitch, inletZ, gillW, inletH, deckW - 2 * passZ, gillR, gillAngle]),
    gill([2 * gillPitch, inletZ, gillW, inletH, deckW - 2 * passZ, gillR, gillAngle]),
    gill([3 * gillPitch, inletZ, gillW, inletH, deckW - 2 * passZ, gillR, gillAngle]),
  ])
  plate = subtract(stock, tools = [
    peg([-postX, -postY, passZ, m3, cutH]),
    peg([-postX, postY, passZ, m3, cutH]),
    peg([postX, -postY, passZ, m3, cutH]),
    peg([postX, postY, passZ, m3, cutH]),
    peg([-fastA, -fastY, passZ, m3, cutH]),
    peg([-fastA, fastY, passZ, m3, cutH]),
    peg([fastA, -fastY, passZ, m3, cutH]),
    peg([fastA, fastY, passZ, m3, cutH]),
    peg([-fastB, -fastY, passZ, m3, cutH]),
    peg([-fastB, fastY, passZ, m3, cutH]),
    peg([fastB, -fastY, passZ, m3, cutH]),
    peg([fastB, fastY, passZ, m3, cutH]),
    peg([-imuPitch / 2, imuRow, passZ, m3, cutH]),
    peg([imuPitch / 2, imuRow, passZ, m3, cutH]),
    pad([-wireOffset, wireY, passZ, wireW, wireD, cutH, wireR]),
    pad([wireOffset, wireY, passZ, wireW, wireD, cutH, wireR]),
    pad([0, -wireY, passZ, wireW, wireD, cutH, wireR]),
    pad([-wireOffset, -strapY, passZ, strapW, strapD, cutH, strapR]),
    pad([-wireOffset, strapY, passZ, strapW, strapD, cutH, strapR]),
    pad([wireOffset, -strapY, passZ, strapW, strapD, cutH, strapR]),
    pad([wireOffset, strapY, passZ, strapW, strapD, cutH, strapR]),
  ])
  return (subtract(plate, tools = [peg([-sonarScrewX, -sonarScrewY, passZ, m3, cutH]), peg([sonarScrewX, -sonarScrewY, passZ, m3, cutH])]) if ENABLE_ULTRASONIC else plate)



def motorBracket():
  blank = wing([outsideX - footW, outsideX, halfSpan - webExtra, faceH, flange + webExtra, ribRun, footD])
  pocket = bay([outsideX - footW + passZ, halfSpan, flange, faceH - passZ, kneeR, 2 * ribY])
  clearL = block([footX, -faceHalf - footD / 2, earT, footW - 2 * passZ, footD, faceH])
  clearR = block([footX, faceHalf + footD / 2, earT, footW - 2 * passZ, footD, faceH])
  frame = subtract(blank, tools = [pocket, clearL, clearR])
  return subtract(frame, tools = [
    peg([fastA, -fastY, passZ, footBore, flange - 2 * passZ]),
    peg([fastA, fastY, passZ, footBore, flange - 2 * passZ]),
    peg([fastB, -fastY, passZ, footBore, flange - 2 * passZ]),
    peg([fastB, fastY, passZ, footBore, flange - 2 * passZ]),
    axle([halfSpan + passZ, 0, axisH, registerD + registerFit, flange - 2 * passZ]),
    axle([halfSpan + passZ, -boltPitch / 2, axisH - boltPitch / 2, m3, flange - 2 * passZ]),
    axle([halfSpan + passZ, -boltPitch / 2, axisH + boltPitch / 2, m3, flange - 2 * passZ]),
    axle([halfSpan + passZ, boltPitch / 2, axisH - boltPitch / 2, m3, flange - 2 * passZ]),
    axle([halfSpan + passZ, boltPitch / 2, axisH + boltPitch / 2, m3, flange - 2 * passZ]),
  ])



def middleDeck():
  stock = pad([0, 0, 0, deckW + 2 * bandOver, depth2 + 2 * bandOver, floorT, plateR + bandOver])
  plate = subtract(stock, tools = [
    peg([-postX, -postY, passZ, m3, cutH]),
    peg([-postX, postY, passZ, m3, cutH]),
    peg([postX, -postY, passZ, m3, cutH]),
    peg([postX, postY, passZ, m3, cutH]),
    peg([-espPitchX / 2, espY - espPitchY / 2, passZ, m3, cutH]),
    peg([-espPitchX / 2, espY + espPitchY / 2, passZ, m3, cutH]),
    peg([espPitchX / 2, espY - espPitchY / 2, passZ, m3, cutH]),
    peg([espPitchX / 2, espY + espPitchY / 2, passZ, m3, cutH]),
    pad([0, -depth2 / 2, passZ, usbW, usbD, cutH, wireR]),
    peg([-driverX - driverPitch / 2, driverY - driverPitch / 2, passZ, m3, cutH]),
    peg([-driverX - driverPitch / 2, driverY + driverPitch / 2, passZ, m3, cutH]),
    peg([-driverX + driverPitch / 2, driverY - driverPitch / 2, passZ, m3, cutH]),
    peg([-driverX + driverPitch / 2, driverY + driverPitch / 2, passZ, m3, cutH]),
    pad([-driverX, driverY - ventPitch, passZ, ventLen, ventD, cutH, ventR]),
    pad([-driverX, driverY, passZ, ventLen, ventD, cutH, ventR]),
    pad([-driverX, driverY + ventPitch, passZ, ventLen, ventD, cutH, ventR]),
    peg([driverX - driverPitch / 2, driverY - driverPitch / 2, passZ, m3, cutH]),
    peg([driverX - driverPitch / 2, driverY + driverPitch / 2, passZ, m3, cutH]),
    peg([driverX + driverPitch / 2, driverY - driverPitch / 2, passZ, m3, cutH]),
    peg([driverX + driverPitch / 2, driverY + driverPitch / 2, passZ, m3, cutH]),
    pad([driverX, driverY - ventPitch, passZ, ventLen, ventD, cutH, ventR]),
    pad([driverX, driverY, passZ, ventLen, ventD, cutH, ventR]),
    pad([driverX, driverY + ventPitch, passZ, ventLen, ventD, cutH, ventR]),
    peg([-buckPitchX / 2, buckY - buckPitchY / 2, passZ, m3, cutH]),
    peg([buckPitchX / 2, buckY + buckPitchY / 2, passZ, m3, cutH]),
    pad([0, buckY - ventPitch / 2, passZ, ventLen, ventD, cutH, ventR]),
    pad([0, buckY + ventPitch / 2, passZ, ventLen, ventD, cutH, ventR]),
    pad([-portX, driverY, passZ, wireD, wireW, cutH, wireR]),
    pad([portX, driverY, passZ, wireD, wireW, cutH, wireR]),
    pad([0, busY, passZ, wireD, wireW, cutH, wireR]),
    pad([-powerX, powerY, passZ, wireD, wireW, cutH, wireR]),
    pad([powerX, powerY, passZ, wireD, wireW, cutH, wireR]),
  ])
  forBuck = (subtract(plate, tools = [peg([-buckPitchX / 2, buckY + buckPitchY / 2, passZ, m3, cutH]), peg([buckPitchX / 2, buckY - buckPitchY / 2, passZ, m3, cutH])]) if LM_LED else plate)
  return (subtract(forBuck, tools = [
    peg([-postX, -upperY, passZ, m3, cutH]),
    peg([-postX, upperY, passZ, m3, cutH]),
    peg([postX, -upperY, passZ, m3, cutH]),
    peg([postX, upperY, passZ, m3, cutH]),
  ]) if USE_INSERT else forBuck)



def topDeck():
  outer = bowl([0, -rearAdd / 2, 0, deckW, depth3 + rearAdd, bodyH, plateR, bodyBevel])
  inner = pad([0, -rearAdd / 2, floorT, deckW - 2 * skin, depth3 + rearAdd - 2 * skin, bodyH, plateR - skin])
  hollow = subtract(outer, tools = [inner])
  tray = subtract(hollow, tools = [
    faceCut([0, -frontY - passZ, plateZ - portZ, portW + portLoosen, portH + portLoosen, skin - 2 * passZ, portR]),
    gill([-gillY + (-3.5) * gillPitch, gillZ, gillW, gillLength - 13, deckW - 2 * passZ, gillR, gillAngle]),
    gill([-gillY + (-2.5) * gillPitch, gillZ, gillW, gillLength - 7, deckW - 2 * passZ, gillR, gillAngle]),
    gill([-gillY + (-1.5) * gillPitch, gillZ, gillW, gillLength - 2, deckW - 2 * passZ, gillR, gillAngle]),
    gill([-gillY + (-0.5) * gillPitch, gillZ, gillW, gillLength - 0, deckW - 2 * passZ, gillR, gillAngle]),
    gill([-gillY + (0.5) * gillPitch, gillZ, gillW, gillLength - 0, deckW - 2 * passZ, gillR, gillAngle]),
    gill([-gillY + (1.5) * gillPitch, gillZ, gillW, gillLength - 2, deckW - 2 * passZ, gillR, gillAngle]),
    gill([-gillY + (2.5) * gillPitch, gillZ, gillW, gillLength - 7, deckW - 2 * passZ, gillR, gillAngle]),
    gill([-gillY + (3.5) * gillPitch, gillZ, gillW, gillLength - 13, deckW - 2 * passZ, gillR, gillAngle]),
    faceCut([-4 * rearPitch, frontY - rearAdd + skin - passZ, rearVentZ, gillW, gillLength - 4 * 3, 2 * skin - 2 * passZ, gillR]),
    faceCut([-3 * rearPitch, frontY - rearAdd + skin - passZ, rearVentZ, gillW, gillLength - 3 * 3, 2 * skin - 2 * passZ, gillR]),
    faceCut([-2 * rearPitch, frontY - rearAdd + skin - passZ, rearVentZ, gillW, gillLength - 2 * 3, 2 * skin - 2 * passZ, gillR]),
    faceCut([-1 * rearPitch, frontY - rearAdd + skin - passZ, rearVentZ, gillW, gillLength - 1 * 3, 2 * skin - 2 * passZ, gillR]),
    faceCut([0 * rearPitch, frontY - rearAdd + skin - passZ, rearVentZ, gillW, gillLength - 0 * 3, 2 * skin - 2 * passZ, gillR]),
    faceCut([1 * rearPitch, frontY - rearAdd + skin - passZ, rearVentZ, gillW, gillLength - 1 * 3, 2 * skin - 2 * passZ, gillR]),
    faceCut([2 * rearPitch, frontY - rearAdd + skin - passZ, rearVentZ, gillW, gillLength - 2 * 3, 2 * skin - 2 * passZ, gillR]),
    faceCut([3 * rearPitch, frontY - rearAdd + skin - passZ, rearVentZ, gillW, gillLength - 3 * 3, 2 * skin - 2 * passZ, gillR]),
    faceCut([4 * rearPitch, frontY - rearAdd + skin - passZ, rearVentZ, gillW, gillLength - 4 * 3, 2 * skin - 2 * passZ, gillR]),
  ])
  plate = subtract(tray, tools = [
    peg([-lidFast, 0, passZ, m3, cutH]),
    peg([lidFast, 0, passZ, m3, cutH]),
    peg([-postX, -upperY, passZ, m3, cutH]),
    peg([-postX, upperY, passZ, m3, cutH]),
    peg([postX, -upperY, passZ, m3, cutH]),
    peg([postX, upperY, passZ, m3, cutH]),
    pad([-tieX, -tieY, passZ, strapW, strapD, cutH, strapR]),
    pad([-tieX, tieY, passZ, strapW, strapD, cutH, strapR]),
    pad([tieX, -tieY, passZ, strapW, strapD, cutH, strapR]),
    pad([tieX, tieY, passZ, strapW, strapD, cutH, strapR]),
    pad([outletX, -outletY, passZ, wireW, wireD, cutH, wireR]),
  ])
  wired = (subtract(plate, tools = [peg([0, -switchY, passZ, toggleD, cutH])]) if MTS_102 else subtract(plate, tools = [block([0, -switchY, passZ, rockW, rockD, cutH])]))
  return (subtract(wired, tools = [
    pad([speakerX, -speakerY + (-3) * grillePitch, passZ, grilleEnd, ventD, cutH, ventR]),
    pad([speakerX, -speakerY + (-2) * grillePitch, passZ, grilleMid, ventD, cutH, ventR]),
    pad([speakerX, -speakerY + (-1) * grillePitch, passZ, grilleLong, ventD, cutH, ventR]),
    pad([speakerX, -speakerY + (0) * grillePitch, passZ, grilleLong, ventD, cutH, ventR]),
    pad([speakerX, -speakerY + (1) * grillePitch, passZ, grilleLong, ventD, cutH, ventR]),
    pad([speakerX, -speakerY + (2) * grillePitch, passZ, grilleMid, ventD, cutH, ventR]),
    pad([speakerX, -speakerY + (3) * grillePitch, passZ, grilleEnd, ventD, cutH, ventR]),
    pad([speakerX, -speakerY - speakerTie, passZ, strapW, strapD, cutH, strapR]),
    pad([jqX, -jqY - jqTie, passZ, strapW, strapD, cutH, strapR]),
    pad([speakerX, -speakerY + speakerTie, passZ, strapW, strapD, cutH, strapR]),
    pad([jqX, -jqY + jqTie, passZ, strapW, strapD, cutH, strapR]),
  ]) if ENABLE_AUDIO else wired)



def sleeve(height):
  tube = peg([0, 0, 0, postD, height])
  lower = (subtract(tube, tools = [peg([0, 0, passZ, insertD, insertH - passZ]), peg([0, 0, height - insertH, insertD, insertH - passZ])]) if USE_INSERT else tube)
  return subtract(lower, tools = [peg([0, 0, passZ, m3, height - 2 * passZ])])



def sonarBracket():
  toe = block([0, (sonarDepth - 2 * sonarReach) / 2, 0, sonarFaceW, sonarDepth, sonarWall])
  face = block([0, (sonarWall - 2 * sonarReach) / 2, sonarWall, sonarFaceW, sonarWall, sonarFaceH - sonarWall])
  blank = union([toe, face])
  return subtract(blank, tools = [
    peg([-sonarScrewX, -sonarScrewY, passZ, m3, sonarWall - 2 * passZ]),
    eye([-eyePitch / 2, sonarWall - sonarReach - passZ, sonarAxis, eyeD + eyeFit, sonarWall - 2 * passZ]),
    block([-sonarTieX, (sonarWall - 2 * sonarReach) / 2, sonarAxis, strapD, sonarWall - 2 * passZ, strapW]),
    peg([sonarScrewX, -sonarScrewY, passZ, m3, sonarWall - 2 * passZ]),
    eye([eyePitch / 2, sonarWall - sonarReach - passZ, sonarAxis, eyeD + eyeFit, sonarWall - 2 * passZ]),
    block([sonarTieX, (sonarWall - 2 * sonarReach) / 2, sonarAxis, strapD, sonarWall - 2 * passZ, strapW]),
  ])



def hatch():
  outer = bowl([0, 0, 0, lidW, lidD, lidH, lidR, lidBevel])
  inner = pad([0, 0, lidT, lidBayW, lidBayD, lidH, lidR - 9])
  capShell = subtract(outer, tools = [inner])
  return subtract(capShell, tools = [
    peg([-lidFast, 0, passZ, m3, lidH - 2 * passZ]),
    peg([lidFast, 0, passZ, m3, lidH - 2 * passZ]),
    pad([-4 * lidPitch, 0, passZ, lidVentW, lidVentD - 26, lidT - 2 * passZ, lidVentR]),
    pad([-3 * lidPitch, 0, passZ, lidVentW, lidVentD - 18, lidT - 2 * passZ, lidVentR]),
    pad([-2 * lidPitch, 0, passZ, lidVentW, lidVentD - 9, lidT - 2 * passZ, lidVentR]),
    pad([-1 * lidPitch, 0, passZ, lidVentW, lidVentD - 3, lidT - 2 * passZ, lidVentR]),
    pad([0 * lidPitch, 0, passZ, lidVentW, lidVentD - 0, lidT - 2 * passZ, lidVentR]),
    pad([1 * lidPitch, 0, passZ, lidVentW, lidVentD - 3, lidT - 2 * passZ, lidVentR]),
    pad([2 * lidPitch, 0, passZ, lidVentW, lidVentD - 9, lidT - 2 * passZ, lidVentR]),
    pad([3 * lidPitch, 0, passZ, lidVentW, lidVentD - 18, lidT - 2 * passZ, lidVentR]),
    pad([4 * lidPitch, 0, passZ, lidVentW, lidVentD - 26, lidT - 2 * passZ, lidVentR]),
  ])



def visor():
  stock = bowl([0, 0, 0, faceW, maskH, maskT, maskR, maskBevel])
  return subtract(stock, tools = [
    pad([-eyeX, -eyeLift, passZ, eyeWidth, eyeHeight, maskT - 2 * passZ, eyeRadius]),
    pad([eyeX, -eyeLift, passZ, eyeWidth, eyeHeight, maskT - 2 * passZ, eyeRadius]),
    pad([0, -usbLift, passZ, portW, portH, maskT - 2 * passZ, portR]),
  ])

def inlay():
  return pad([0, 0, 0, eyeWidth - 2 * inlayPlay, eyeHeight - 2 * inlayPlay, inlayT, eyeRadius - inlayPlay])


rimW = lidBayW - 1.6
rimD = packD + 18
rimT = 4
rimR = 13
rimInnerR = 1.2
rimSlotW = strapW + 1
rimSlotD = strapD + 0.6
mouthW = wireW + 2
mouthD = wireD + 8
railT = 5.2
railHalf = 7
railStart = tieX - railHalf
railEnd = lidFast + 6.5
railW = railEnd - railStart
railD = 2 * tieY + 12
railR = 5.5
railMid = (railStart + railEnd) / 2
railNeck = 8
reliefW = railEnd - tieX - railHalf + 2
reliefX = tieX + railHalf + reliefW / 2
reliefY = railNeck + railD / 4
nutAF = 5.5
nutFit = 0.35
nutHex = nutAF + nutFit
nutDepth = 2.8
nutSeatZ = railT - nutDepth
railBore = m3 + 0.2

def packRim():
  frame = pad([0, 0, 0, rimW, rimD, rimT, rimR])
  span = rimT - 2 * passZ
  return subtract(frame, tools = [
    pad([0, 0, passZ, packW + 2 * packPlay, packD + 2 * packPlay, span, rimInnerR]),
    pad([outletX, outletY, passZ, mouthW, mouthD, span, rimInnerR]),
    pad([-tieX, -tieY, passZ, rimSlotW, rimSlotD, span, rimInnerR]),
    pad([-tieX, tieY, passZ, rimSlotW, rimSlotD, span, rimInnerR]),
    pad([tieX, -tieY, passZ, rimSlotW, rimSlotD, span, rimInnerR]),
    pad([tieX, tieY, passZ, rimSlotW, rimSlotD, span, rimInnerR]),
  ])

def nutRail():
  blank = pad([railMid, 0, 0, railW, railD, railT, railR])
  span = railT - 2 * passZ
  socket = movePart(spin(hexStock([nutHex,nutHex*hexFactor,nutSeatZ,nutDepth-passZ]),(0,1,0),-90),[lidFast,0,0])
  return subtract(blank, tools = [
    pad([reliefX, -reliefY, passZ, reliefW, railD / 2, span, railR]),
    pad([reliefX, reliefY, passZ, reliefW, railD / 2, span, railR]),
    pad([tieX, -tieY, passZ, rimSlotW, rimSlotD, span, rimInnerR]),
    pad([tieX, tieY, passZ, rimSlotW, rimSlotD, span, rimInnerR]),
    peg([lidFast, 0, passZ, railBore, span]),
    socket,
  ])
items={}
items["lowerDeck"]=(movePart(baseDeck(), at = [0, 0, z1]),"#252B35")
items["electronicsDeck"]=(movePart(middleDeck(), at = [0, 0, z2]),"#FF652C")
items["batteryDeck"]=(movePart(flipX(topDeck()), at = [0, 0, plateZ]),"#F4F2E9")
items["cover"]=(movePart(flipX(hatch()), at = [0, 0, plateZ + lidH]),"#353F4B")
items["faceplate"]=(liftFace(flipX(visor()), at = [0, frontY - maskT, maskZ]),"#111B27")
items["leftEye"]=(liftFace(inlay(), at = [-eyeX, frontY, maskZ + eyeLift]),"#43E5D8")
items["rightEye"]=(liftFace(inlay(), at = [eyeX, frontY, maskZ + eyeLift]),"#43E5D8")
items["mountL"]=(movePart(flipZ(flipX(motorBracket())), at = [0, 0, z1]),"#333740")
items["shortLF"]=(movePart(sleeve(gap1), at = [-postX, -postY, z1 + floorT]),"#45505D")
items["longLF"]=(movePart(sleeve(gap2), at = [-postX, -upperY, z2 + floorT]),"#45505D")
items["shortLB"]=(movePart(sleeve(gap1), at = [-postX, postY, z1 + floorT]),"#45505D")
items["longLB"]=(movePart(sleeve(gap2), at = [-postX, upperY, z2 + floorT]),"#45505D")
items["mountR"]=(movePart(flipX(motorBracket()), at = [0, 0, z1]),"#333740")
items["shortRF"]=(movePart(sleeve(gap1), at = [postX, -postY, z1 + floorT]),"#45505D")
items["longRF"]=(movePart(sleeve(gap2), at = [postX, -upperY, z2 + floorT]),"#45505D")
items["shortRB"]=(movePart(sleeve(gap1), at = [postX, postY, z1 + floorT]),"#45505D")
items["longRB"]=(movePart(sleeve(gap2), at = [postX, upperY, z2 + floorT]),"#45505D")
items["packStop"]=(movePart(packRim(),[0,0,plateZ]),"#FF652C")
items["railRgt"]=(movePart(nutRail(),[0,0,z3-railT]),"#FF652C")
items["railLft"]=(movePart(flipZ(nutRail()),[0,0,z3-railT]),"#FF652C")
if ENABLE_ULTRASONIC: items["rangeBracket"]=(movePart(flipZ(flipX(sonarBracket())), at = [0, 0, z1]),"#333740")
if SHOW_BOM: items["motorL"]=(flipZ(block([motorX, 0, -motorSide / 2, motorLen, motorSide, motorSide])),"#27303B")
if SHOW_BOM: items["connectorL"]=(flipZ(block([jackX, 0, -jackH / 2, jackLen, jackW, jackH])),"#45505D")
if SHOW_BOM: items["wheelL"]=(flipZ(subtract(axle([wheelX, 0, 0, wheelD, wheelW]), tools = [axle([wheelX + passZ, 0, 0, wheelBore, wheelW - 2 * passZ])])),"#27303B")
if SHOW_BOM: items["hubL"]=(flipZ(subtract(hexStock([hubAcrossFlats, hubAcrossFlats * hexFactor, halfSpan + bushingBossH, wheelX - halfSpan - bushingBossH]), tools = [axle([halfSpan, 0, 0, shaftD + borePlay, wheelX - halfSpan - passZ])])),"#333740")
if SHOW_BOM: items["spindleL"]=(flipZ(axle([halfSpan, 0, 0, shaftD, shaftLen])),"#45505D")
if SHOW_BOM: items["bossL"]=(flipZ(subtract(axle([halfSpan, 0, 0, registerD, bushingBossH]), tools = [axle([halfSpan + passZ, 0, 0, shaftD + borePlay, bushingBossH - 2 * passZ])])),"#45505D")
if SHOW_BOM: items["driverL"]=(block([-driverX, driverY, pcbZ, driverW, driverD, pcbT]),"#17886A")
if SHOW_BOM: items["capL"]=(peg([-driverX, driverY + driverCapY, pcbZ + pcbT, driverCapD, driverHeadroom]),"#45505D")
if SHOW_BOM: items["heatsinkL"]=(block([-driverX, driverY + driverSinkY, pcbZ + pcbT, driverSinkW, driverSinkW, driverHeadroom]),"#407DCF")
if SHOW_BOM: items["motorR"]=(block([motorX, 0, -motorSide / 2, motorLen, motorSide, motorSide]),"#27303B")
if SHOW_BOM: items["connectorR"]=(block([jackX, 0, -jackH / 2, jackLen, jackW, jackH]),"#45505D")
if SHOW_BOM: items["wheelR"]=(subtract(axle([wheelX, 0, 0, wheelD, wheelW]), tools = [axle([wheelX + passZ, 0, 0, wheelBore, wheelW - 2 * passZ])]),"#27303B")
if SHOW_BOM: items["hubR"]=(subtract(hexStock([hubAcrossFlats, hubAcrossFlats * hexFactor, halfSpan + bushingBossH, wheelX - halfSpan - bushingBossH]), tools = [axle([halfSpan, 0, 0, shaftD + borePlay, wheelX - halfSpan - passZ])]),"#333740")
if SHOW_BOM: items["spindleR"]=(axle([halfSpan, 0, 0, shaftD, shaftLen]),"#45505D")
if SHOW_BOM: items["bossR"]=(subtract(axle([halfSpan, 0, 0, registerD, bushingBossH]), tools = [axle([halfSpan + passZ, 0, 0, shaftD + borePlay, bushingBossH - 2 * passZ])]),"#45505D")
if SHOW_BOM: items["driverR"]=(block([driverX, driverY, pcbZ, driverW, driverD, pcbT]),"#17886A")
if SHOW_BOM: items["capR"]=(peg([driverX, driverY + driverCapY, pcbZ + pcbT, driverCapD, driverHeadroom]),"#45505D")
if SHOW_BOM: items["heatsinkR"]=(block([driverX, driverY + driverSinkY, pcbZ + pcbT, driverSinkW, driverSinkW, driverHeadroom]),"#407DCF")
if SHOW_BOM: items["battery"]=(block([0, 0, plateZ, packW, packD, packH]),"#232833")
if SHOW_BOM: items["imu"]=(block([0, 0, z1 + floorT + imuRise, imuW, imuD, pcbT]),"#3575C8")
if SHOW_BOM: items["esp"]=(block([0, espY, pcbZ, espW, espD, espH]),"#17886A")
if SHOW_BOM: items["buck"]=(block([0, buckY, pcbZ, buckW, buckD, buckH]),"#3979BE")
if SHOW_BOM: items["switchBody"]=(((peg([0, switchY, z3 - switchBelow, toggleD, switchBelow + floorT + bladeH]) if MTS_102 else block([0, switchY, z3 - switchBelow, rockW, rockD, switchBelow + floorT + buttonH]))),"#FF652C")
if SHOW_BOM & ENABLE_AUDIO: items["speaker"]=(peg([speakerX, speakerY, plateZ, speakerD, speakerH]),"#27303B")
if SHOW_BOM & ENABLE_AUDIO: items["player"]=(block([jqX, jqY, plateZ, jqSide, jqSide, pcbT]),"#17886A")
if SHOW_BOM & ENABLE_ULTRASONIC: items["rangePcb"]=(block([0, mountFace + sonarWall + pcbT / 2, sonarPcbZ - sonarH / 2, sonarW, pcbT, sonarH]),"#17886A")
if SHOW_BOM & ENABLE_ULTRASONIC: items["txL"]=(eye([-eyePitch / 2, mountFace + sonarWall, sonarPcbZ, eyeD, eyeLen]),"#45505D")
if SHOW_BOM & ENABLE_ULTRASONIC: items["txR"]=(eye([eyePitch / 2, mountFace + sonarWall, sonarPcbZ, eyeD, eyeLen]),"#45505D")

def stl(s,path):
    mesh=BRepMesh_IncrementalMesh(s,0.042,False,0.16,False)
    assert mesh.IsDone()
    wr=StlAPI_Writer()
    wr.ASCIIMode=False
    assert wr.Write(s,str(path))
    mesh=trimesh.load_mesh(path,process=True)
    # OCC emits a zero-length edge at the pole of a spherical corner.
    # Remove only triangles with a literally repeated vertex, never fill holes.
    f=mesh.faces
    mesh.update_faces((f[:,0]!=f[:,1]) & (f[:,1]!=f[:,2]) & (f[:,0]!=f[:,2]))
    mesh.remove_unreferenced_vertices()
    return mesh
def export_step(subset,name):
    doc=TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    st=XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct=XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    parent=st.NewShape()
    TDataStd_Name.Set_s(parent,TCollection_ExtendedString(name))
    for key,(s,col) in subset.items():
        label=st.AddShape(s,False)
        TDataStd_Name.Set_s(label,TCollection_ExtendedString(key))
        ct.SetColor(label,Quantity_Color(*(int(col[i:i+2],16)/255 for i in (1,3,5)),Quantity_TOC_sRGB),XCAFDoc_ColorGen)
        inst=st.AddComponent(parent,label,TopLoc_Location())
        TDataStd_Name.Set_s(inst,TCollection_ExtendedString(key))
    st.UpdateAssemblies()
    wr=STEPCAFControl_Writer()
    wr.SetColorMode(True)
    wr.SetNameMode(True)
    assert wr.Transfer(doc,STEPControl_AsIs)
    path=name+'.step'
    assert wr.Write(path)==IFSelect_RetDone
    reader=STEPControl_Reader()
    assert reader.ReadFile(path)==IFSelect_RetDone
    reader.TransferRoots()
    result=reader.OneShape()
    info=dict(solids=solid_count(result),valid=BRepCheck_Analyzer(result).IsValid(),volume_mm3=round(vol(result),4),bounds_mm=bounds(result).round(5).tolist())
    print(name,info)
    # Tiny blended tread faces need adaptive integration after STEP converts surfaces.
    def integrated(body):
        props=GProp_GProps()
        BRepGProp.VolumeProperties_s(body,props,1.e-8)
        return props.Mass()
    info['integrated_mm3']=integrated(result)
    info['export_delta_mm3']=abs(info['integrated_mm3']-sum(integrated(v[0]) for v in subset.values()))
    print('Adaptive STEP volume difference in mm3',info['export_delta_mm3'],flush=True)
    assert info['valid'] and info['solids']==len(subset) and info['export_delta_mm3']<0.05
    return info
