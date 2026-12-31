"""Run python Render.py in this folder with Python, Pillow, numpy, opencv-python and FFmpeg.
Edit Project.json to change the script, titles, seconds or photo numbers.
Each photo pair is [number, vertical crop position] from 0 (top) to 1 (bottom).
Use a filename in place of a number for new images in Photos.
"""
from pathlib import Path
import json
import subprocess
import sys
import cv2
import numpy as np
from PIL import Image, ImageFont, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent
cues = json.loads((ROOT / 'Project.json').read_text(encoding='utf8'))
W, H, FPS = 1920, 1080, 30
mint = '#91d3c4'
white = '#f6faff'
font_dir = Path('C:/Windows/Fonts')
bold = str(font_dir / 'seguisb.ttf')
heavy = str(font_dir / 'seguisb.ttf')
cv2.setNumThreads(3)

def background():
    x, y = np.meshgrid(np.linspace(-1,1,960), np.linspace(-1,1,540))
    glow = np.exp(-((x+.9)**2 + (y+.45)**2)*3)
    blue = np.exp(-((x-.92)**2 + (y-.12)**2)*3)
    rgb = np.stack([9+glow*5+blue*8,14+glow*17+blue*12,22+glow*17+blue*25],axis=2)
    return Image.fromarray(rgb.astype('uint8')).resize((W,H))

base = background()

def ribbons(phase, strength):
    layer = np.zeros((540,960,3),np.uint8)
    x = np.arange(960)
    for n in range(52):
        f = n/51
        y = 314 + 93*np.sin(x/177 + phase + f*1.45) + 108*np.cos(x/303 - phase*.6 + f*1.22)
        y += 120*f + 48*np.sin(x/130 + f*2)
        points = np.column_stack((x,y)).astype('int32')
        color = (int(160-96*f),int(112+70*f),int(65+25*f))
        cv2.polylines(layer,[points],False,color,1,cv2.LINE_AA)
    light = cv2.GaussianBlur(layer,(0,0),11)
    result = cv2.addWeighted(layer,.58*strength,light,.78*strength,0)
    fade = np.clip((np.arange(540)-224)/110,0,1).astype('float32')
    result = (result*fade[:,None,None]).astype('uint8')
    return cv2.resize(result,(W,H))

def text(draw, words, y, size, color=white, face=bold, spacing=0, width=1720):
    if not words:
        return
    font = ImageFont.truetype(face,size)
    while draw.textlength(words,font=font)+spacing*len(words)>width:
        size -= 1
        font = ImageFont.truetype(face,size)
    start = (W-draw.textlength(words,font=font)-spacing*(len(words)-1))/2
    dot = start + draw.textlength('rish',font=font) + 4*spacing - 1
    for char in words:
        draw.text((start,y),char,font=font,anchor='lm',fill=mint if char=='|' or (words=='rish.infocus' and start>=dot) else color)
        start += draw.textlength(char,font=font)+spacing

def logo(draw):
    x,y=960,153
    for left, right, color in [(-65,-42,mint),(-30,-7,mint),(5,28,white),(40,63,white)]:
        draw.polygon([(x+left+22,y-36),(x+right+22,y-36),(x+right,y+36),(x+left,y+36)],fill=color)

def photo(canvas, spec, rect):
    number, focus = spec
    if isinstance(number, int):
        name = f'{number:02}.png' if number in (26,27) else f'{number:02}.jpeg'
    else:
        name = number
    original = ImageOps.exif_transpose(Image.open(ROOT/'Photos'/name)).convert('RGB')
    x,y,w,h = rect
    # Keep the subject and award inside the camera-safe area.
    crops = {21:(290,470,800,1085), 1:(0,860,900,1530), 3:(0,515,1200,1500),
             25:(0,920,3120,3290), 27:(70,180,855,1125), 19:(0,220,720,940),
             15:(0,330,1200,1290)}
    if number in crops:
        original = original.crop(crops[number])
    if number == 26:
        original = original.crop((252,0,1290,1024))
    tile = ImageOps.fit(original,(w,h),Image.Resampling.LANCZOS,centering=(.88 if number==11 else .5,focus))
    mask = Image.new('L',(w,h))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),radius=10,fill=255)
    canvas.paste(tile,(x,y),mask)
    ImageDraw.Draw(canvas).rounded_rectangle((x,y,x+w-1,h+y-1),radius=10,outline='#67707a',width=1)

def design(cue):
    img = base.copy()
    draw = ImageDraw.Draw(img)
    title, detail = cue['title'], cue['detail']
    if cue['style']=='intro':
        boxes = [(62,84,536,760),(1322,84,536,760)]
        for spec,rect in zip(cue['photos'],boxes,strict=True):
            photo(img,spec,rect)
        text(draw,title,202,94,face=str(font_dir / 'seguisbi.ttf'),width=680)
        text(draw,detail,322,51,mint,spacing=4,width=670)
    elif cue['photos']:
        text(draw,title,88,72,face=heavy,spacing=1)
        if detail:
            text(draw,detail,166,40,mint,spacing=1)
        top = 229 if detail else 171
        boxes = [(62,top,550,655),(636,top,648,436),(1308,top,550,655)]
        if cue['scene']==4:
            boxes[0] = (62,top,550,418)
            boxes[2] = (1308,top,550,550)
        if cue['scene']==3:
            boxes[1] = (636,top,648,487)
        for spec,rect in zip(cue['photos'],boxes,strict=True):
            photo(img,spec,rect)
        draw.line((62,top-22,1858,top-22),fill='#38414d',width=1)
    else:
        logo(draw)
        if cue['style']=='brand':
            text(draw,title,320,171,face=heavy,spacing=0)
            text(draw,detail,478,46,mint,spacing=4)
        else:
            text(draw,title,318,85,face=heavy)
            text(draw,detail,435,48,mint,spacing=2)
    return cv2.cvtColor(np.asarray(img),cv2.COLOR_RGB2BGR)

def frame(index,t):
    still = cards[index]
    if not cues[index]['photos']:
        return cv2.add(still,ribbons(t*.48+index*.7,.32))
    # A very small push-in keeps the headings steady and the photos aligned.
    zoom = 1 + t*.009
    matrix = np.array([[zoom,0,(1-zoom)*960],[0,zoom,(1-zoom)*285]])
    return cv2.warpAffine(still,matrix,(W,H))

def export():
    total = sum(round(c['seconds']*FPS) for c in cues)
    command = ['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24',
        '-s','1920x1080','-r',str(FPS),'-i','pipe:0','-an','-c:v','libx264','-preset','veryfast',
        '-crf','17','-pix_fmt','yuv420p','-movflags','+faststart','rish.infocus.mp4']
    previous = None
    with subprocess.Popen(command,stdin=subprocess.PIPE,cwd=ROOT) as encoder:
        for index,cue in enumerate(cues):
            count = round(cue['seconds']*FPS)
            for n in range(count):
                current = frame(index,n/count)
                fade_frames = 12 if index==len(cues)-1 else 26
                if previous is not None and n<fade_frames:
                    blend = (n+1)/fade_frames
                    blend = blend*blend*(3-2*blend)
                    current = cv2.addWeighted(previous,1-blend,current,blend,0)
                encoder.stdin.write(current.tobytes())
            previous = current
            print(index+1, '/',len(cues),flush=True)
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError('FFmpeg failed')
    print(total/FPS,'seconds')

def write_guide():
    (ROOT/'Cues.js').write_text('const cues = '+json.dumps(cues,ensure_ascii=False),encoding='utf8')
    lines = ['# rish.infocus · Pitch timing', '', 'Start with the Gaana portrait and AI Engineer introduction. Use the first words of each line to cue the next visual.', '',
             '| Time | Scene | Visual | Spoken line |','| --- | --- | --- | --- |']
    def stamp(frames):
        minutes, seconds = divmod(frames/FPS,60)
        return f'{int(minutes)}:{seconds:04.1f}'
    start=0
    for cue in cues:
        end = start+round(FPS*cue['seconds'])
        title = cue['title'].replace('|','·')
        if cue['detail']:
            title += ' / ' + cue['detail'].replace('|','·')
        lines.append(f"| {stamp(start)} – {stamp(end)} | {cue['scene']} | {title} | {cue['speech']} |")
        start=end
    pitch = ['# rish.infocus · 75-second pitch', '', 'Use the timestamps as cues. Speak only the lines below them.', '']
    start = 0
    for cue in cues:
        pitch.extend([f"**{stamp(start)}**", '', cue['speech'], ''])
        start += round(cue['seconds']*FPS)
    (ROOT/'Pitch.md').write_text('\n'.join(pitch),encoding='utf8')
    (ROOT/'Timing.md').write_text('\n'.join(lines),encoding='utf8')

cards = [design(c) for c in cues]
(ROOT/'Slides').mkdir(exist_ok=True)
for index,card in enumerate(cards):
    cv2.imwrite(str(ROOT/'Slides'/f'{index+1:02}.png'),frame(index,0))
for index,name in [(0,'Opening'),(-1,'Closing')]:
    cv2.imwrite(str(ROOT/(name+'.png')),frame(index,0))
if '--preview' in sys.argv:
    thumbs = [cv2.resize(slide,(480,270),interpolation=cv2.INTER_AREA) for slide in cards]
    while len(thumbs)%3: thumbs.append(np.zeros_like(thumbs[0]))
    cv2.imwrite(str(ROOT.parent/'preview.jpg'),np.vstack([np.hstack(thumbs[n:n+3]) for n in range(0,len(thumbs),3)]))
else:
    write_guide()
    export()
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i','rish.infocus.mp4','-vf','setpts=0.8*PTS,fps=30','-c:v','libx264','-preset','veryfast','-crf','17','-movflags','+faststart','rish.infocus 60s.mp4'],cwd=ROOT,check=True)





