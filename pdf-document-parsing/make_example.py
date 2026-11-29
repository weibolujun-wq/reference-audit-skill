"""Geometry-defined independent fixture: no hidden data or official cases."""
import argparse
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('output',type=Path)
ap.add_argument('--font',type=Path,help='Optional Unicode TrueType font path')
args=ap.parse_args()
math_font='Helvetica'
if args.font:
    pdfmetrics.registerFont(TTFont('ExampleMath',str(args.font)))
    math_font='ExampleMath'
c=Canvas(str(args.output),pagesize=(620,780))
def header(num):
    c.setFont('Helvetica',9)
    c.drawString(44,752,'Materials measurement notes')
    c.drawString(308,24,str(num))
def band(top,offset):
    for i in range(4):
        for col,x in enumerate((42,226,410)):
            c.setFont('Helvetica',10)
            c.drawString(x,top-i*18,f'{chr(65+col)}{offset+i}: stable specimen response.')
header(1);c.setFont('Helvetica-Bold',15);c.drawString(42,703,'1 Experimental design');band(672,1)
c.setFont('Helvetica-Bold',15);c.drawString(42,540,'1.1 Calibration across the three independent sample collection stations');band(510,5)
c.showPage();header(2);c.setFont('Helvetica-Bold',15);c.drawString(42,703,'2 Measurements')
c.setFont('Helvetica',11);c.drawString(42,668,'Table 1: Controlled readings')
xs=[42,140,245,350];ys=[641,614,587,560,533]
for y in (641,587,560,533):c.line(xs[0],y,xs[-1],y)
c.line(xs[1],614,xs[-1],614)
for x in (xs[0],xs[1],xs[-1]):c.line(x,533,x,641)
c.line(xs[2],533,xs[2],614)
for x,y,v in [(48,609,'Sample'),(180,623,'Response'),(147,595,'Dry (mV)'),(251,595,'Wet (mV)'),(48,570,'A'),(147,570,'0'),(251,570,'-4.5'),(48,543,'B'),(147,543,'7.3'),(251,543,'2.1')]:c.drawString(x,y,v)
c.setFont(math_font,14);c.drawString(42,466,'α')
x=42+pdfmetrics.stringWidth('α',math_font,14)
c.setFont(math_font,9);c.drawString(x,462,'i');x+=pdfmetrics.stringWidth('i',math_font,9)
c.setFont(math_font,14);c.drawString(x,466,' = β');x+=pdfmetrics.stringWidth(' = β',math_font,14)
c.setFont(math_font,9);c.drawString(x,472,'2');c.setFont(math_font,14);c.drawString(206,466,'(1)')
c.showPage();header(3);c.setFont('Helvetica-Bold',15);c.drawString(42,704,'3 Discussion')
for i in range(6):
 c.setFont('Helvetica',10);c.drawString(44,663-20*i,f'{i+1}. Measurements from this sample were processed at the original acquisition rate.')
c.save()
