from pathlib import Path
import fitz
ROOT=Path(__file__).parent/'documents'; ROOT.mkdir(exist_ok=True)
def make(name,pages):
    d=fitz.open()
    for lines in pages:
        p=d.new_page(); p.insert_text((50,60),'\n'.join(lines),fontsize=13)
    d.save(ROOT/name); d.close()
make('report.pdf',[['Annual report','Project Atlas launched in April.','Director: Mira Shah.','Office: Pune.'],['Revenue 2024: 100 lakh','Revenue 2025: 125 lakh','Region: West'],['Region: East','Revenue 2025: 80 lakh','Status: provisional']])
d=fitz.open()
for rows in [[['Product','Units','Price'],['Alpha','10','20'],['Beta','15','30']],[['Product','Units','Price'],['Gamma','25','40']]]:
    p=d.new_page(); p.insert_text((50,40),'Inventory (continued)' if p.number else 'Inventory')
    for i,row in enumerate(rows):
        for j,val in enumerate(row):
            x=50+j*140;y=60+i*35;p.draw_rect(fitz.Rect(x,y,x+140,y+35));p.insert_text((x+8,y+22),val)
d.save(ROOT/'tables.pdf');d.close()
d=fitz.open();p=d.new_page();p.insert_text((50,40),'Quarterly sales (units)');p.draw_line((70,300),(450,300));p.draw_line((70,300),(70,70))
for i,(q,v) in enumerate(zip(['Q1','Q2','Q3','Q4'],[10,20,15,30])):
    x=100+i*85;p.draw_rect(fitz.Rect(x,300-v*6,x+45,300),fill=(.2,.4,.8));p.insert_text((x,320),q);p.insert_text((x,290-v*6),str(v))
p=d.new_page();p.insert_text((50,40),'Request flow');
for i,label in enumerate(['Client','Gateway','Database']):
    x=40+i*170;p.draw_rect(fitz.Rect(x,100,x+110,150));p.insert_text((x+10,130),label)
    if i<2:
        p.draw_line((x+110,125),(x+170,125));p.draw_line((x+160,119),(x+170,125));p.draw_line((x+160,131),(x+170,125))
d.save(ROOT/'visual.pdf');d.close()
s=fitz.open();p=s.new_page();p.insert_text((50,100),'Scanned receipt\nVendor: Cedar Books\nReceipt number: 4712',fontsize=22);pix=p.get_pixmap(dpi=180);d=fitz.open();p=d.new_page();p.insert_image(p.rect,pixmap=pix);d.save(ROOT/'scan.pdf')
