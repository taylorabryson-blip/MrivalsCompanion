# Pack Blender v4 renders into parts/sprites.js (buildings, national wonders, units, resource icons)
import base64, io, sys
from PIL import Image
D = sys.argv[1]
types = [('city',3),('housing',3),('intel',2),('rig',2),('fishfarm',2),('windfarm',2),('factory',3),('bank',3),('hospital',3),('univ',3),('techhub',2),('port',3),('embassy',3),('culture',3),('post',3),('barracks',3),('airbase',3),('silo',1),('shield',2),
         ('farm',3),('lumber',3),('mine',3),('oilwell',3),('nuclear',2),('fin',2),('silicon',2),('steel',2),('petro',2),('temple',2),('terraces',2),('reserve',2),('hacienda',2),('shipyard',2),('fortress',2)]
keys = [f'{t}_{L}' for t, n in types for L in range(1, n + 1)]
units = 'truck tank destroyer carrier heli fighter bomber artillery sam sub battleship drone missile landing blackhawk hyper'.split()
res = 'grain timber iron coal oil gold uranium rare spices fish cotton copper rubber silver diamonds gas lithium marble'.split()
BW, BH = 192, 184
def pack(imgs, cw, ch, crop, q=86):
    at = Image.new('RGBA', (cw * len(imgs), ch), (0, 0, 0, 0))
    for i, f in enumerate(imgs):
        im = Image.open(f).convert('RGBA')
        if crop == 'auto':
            x0, y0, x1, y1 = im.getbbox(); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; h = max(x1 - x0, y1 - y0) / 2 * 1.08
            im = im.crop((int(cx - h), int(cy - h), int(cx + h), int(cy + h)))
        elif crop: im = im.crop(crop)
        at.alpha_composite(im.resize((cw, ch), Image.LANCZOS), (i * cw, 0))
    b = io.BytesIO(); at.save(b, 'WEBP', quality=q, method=6); return base64.b64encode(b.getvalue()).decode(), at
# 512px renders: same framing as the 256px ones, crop scaled x2
b1, a1 = pack([f'{D}/{k}.png' for k in keys], BW, BH, (40, 28, 472, 440))
b2, a2 = pack([f'{D}/unit_{u}_top.png' for u in units], 128, 128, None)
b3, a3 = pack([f'{D}/unit_{u}.png' for u in units], 160, 120, (0, 64, 512, 448))
b4, a4 = pack([f'{D}/res_{r}.png' for r in res], 64, 64, 'auto', 90)
a1.save('shots/atlas_b.png'); a2.save('shots/atlas_top.png'); a3.save('shots/atlas_side.png'); a4.save('shots/atlas_res.png')
q = lambda l: '[' + ','.join('"%s"' % x for x in l) + ']'
open('parts/sprites.js', 'w').write('/* 3D sprites rendered in Blender (blender_v4.py): every building at each level, national wonders, military units and resources */\n'
  f'const SPR_KEYS = {q(keys)}, SPR_W = {BW}, SPR_H = {BH};\nconst SPR_SRC = "data:image/webp;base64,{b1}";\n'
  f'const UNIT_NAMES = {q(units)}, UNIT_T = 128, UNIT_TOP = "data:image/webp;base64,{b2}", UNIT_SIDE = "data:image/webp;base64,{b3}";\n'
  f'const RES_ICONS = {q(res)}, RES_SRC = "data:image/webp;base64,{b4}";\n'
  'const SPR_NAMES = [...new Set(SPR_KEYS.map(k => k.split("_")[0]))], sprKey = (type, lvl) => { let L = lvl; while (L > 1 && !SPR_KEYS.includes(type + "_" + L)) L--; return SPR_KEYS.indexOf(type + "_" + L); };\n')
print(len(b1) // 1024, len(b2) // 1024, len(b3) // 1024, len(b4) // 1024, 'KB')
