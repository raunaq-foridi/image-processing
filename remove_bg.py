from PIL import Image, ImageSequence
import numpy as np
import scipy as sp
from collections import Counter

QUANT = 8


def detect_background(image):
    '''Use the border to detect the main background colour'''

    pixels = np.array(image.convert("RGB"))
    h, w, _ = pixels.shape

    border = np.concatenate([
        pixels[0,:,:],
        pixels[-1,:,:],
        pixels[:,0,:],
        pixels[:,-1,:]
    ])

    #Quantise to ignore minor variations

    quantised = (border//QUANT) * QUANT

    counts = Counter(map(tuple,quantised))
    dominant = counts.most_common(1)[0][0]

    #Assume this is the background colour

    return np.array(dominant, dtype=np.float32)


def remove_background(input_path,output_path,tolerance=30):

    image = Image.open(input_path).convert("RGB")
    pixels = np.array(image).astype(np.float32)

    background = detect_background(image)
    print("Detected BG colour: "+str(background))

    #For each pixel, find the colour distance to the bg colour

    distance = np.sqrt(np.sum( (pixels-background)**2,axis=2))

    candidates = distance<=tolerance
    #8-connectivity for now
    labels,count= sp.ndimage.label(candidates, structure=np.ones((3,3)))

    boundary_labels= np.unique(np.concatenate([
        labels[0,:],
        labels[-1,:],
        labels[:,0],
        labels[:,-1]
    ]))

    background_mask = np.isin(labels,boundary_labels)

    #Label = 0 means non-candidate for the background in the first place
    background_mask &= (labels != 0)

    #Apply transparency
    rgba = np.array(image.convert("RGBA"))
    rgba[background_mask,3] = 0

    result = Image.fromarray(rgba)
    result.save(output_path)

    print(f"Removed {background_mask.sum()} pixels")


def remove_background_gif(input_path,output_path,tolerance=30,radius=1):

    gif = Image.open(input_path)
    frames = []
    durations = []
    #radius/diameter unused for now.
    diameter = 2*radius+1
    for frame in ImageSequence.Iterator(gif):
        
        duration = frame.info.get("duration",gif.info.get("duration",100))
        durations.append(duration)

        frame = frame.convert("RGBA")

        #remove_background code
        pixels = np.array(frame).astype(np.float32)

        background = detect_background(frame)
        print("Detected BG colour: "+str(background))

        #For each pixel, find the colour distance to the bg colour

        distance = np.sqrt(np.sum( (pixels[:,:,:3]-background)**2,axis=2))

        candidates = distance<=tolerance

        #Morphological Closing: Dilate and erode the image to emulate
        #more tolerant connectivity

        if radius > 0:
            structure = np.ones((diameter,diameter))

            connected_candidates = sp.ndimage.binary_closing(
                candidates,
                structure= np.ones((diameter,diameter)),
                border_value=1
            )
        else:
            connected_candidates = candidates


        labels,count= sp.ndimage.label(connected_candidates, structure=np.ones((3,3)))

        boundary_labels= np.unique(np.concatenate([
            labels[0,:],
            labels[-1,:],
            labels[:,0],
            labels[:,-1]
        ]))

        background_mask = np.isin(labels,boundary_labels)

        #Label = 0 means non-candidate for the background in the first place
        background_mask &= (labels != 0)
        background_mask &= candidates

        #Apply transparency
        rgba = np.array(frame.convert("RGBA"))
        rgba[background_mask,3] = 0

        result = Image.fromarray(rgba)

        alpha = result.getchannel("A")
        paletted = result.convert("RGB").quantize(colors=255,method=Image.Quantize.FASTOCTREE)

        palette = paletted.getpalette()
        palette = palette[:768]
        palette += [0]* (768-len(palette))

        paletted.putpalette(palette)

        transparent_mask = alpha.point(lambda a: 255 if a<128 else 0)
        paletted.paste(255, mask = transparent_mask)

        frames.append(paletted)

    frames[0].save(
            output_path,
            save_all=True,
            append_images=frames[1:],
            duration=durations,
            loop=gif.info.get("loop", 0),
            disposal=2,
            transparency=255,
            background=255,
            optimize=False
        )
    

