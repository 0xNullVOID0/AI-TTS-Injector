import time
import cv2
import easyocr
import numpy as np
from helpers import Color, pprint
from config_handler import config
from image_processor import process_image
from mkb_handler import mkb
from profiler import profiler
from text_processor import process_ocr
from queue_handler import q


# Verify cuda stuff for ocr debugging
# import os
# import torch
# print(f"CUDA status: {torch.cuda.is_available()}")
# print(f"DEBUG: Torch sees GPU: {torch.cuda.is_available()}")
# print(f"DEBUG: Torch device name: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'None'}")
# print(f"DEBUG: Python executable: {os.sys.executable}")
reader = easyocr.Reader(['en'], gpu=True)
ocr_counter = 0

# TODO resize ocr image and other ocr pre and or post processing for more accurate scans
# TODO turn into proper class

@profiler.time_profile
def send(text, voice):
    # prevent empty requests
    if not text or not text.strip():
        print("EMPTY text")
        return

    # the download worker calls the voice API through the VoiceEngine, so only the text and voice are queued
    q.add({"text": text, "voice": voice}, "download")

@profiler.time_profile
def start_processing(window):    
    with config.testing_lock: # prevent wasteful scanning if test limit already reached
        if config.testing and config.tested:
            pprint("TESTING LIMIT REACHED, SKIPPING SCAN", Color.WARNING)
            config.duplicate = True
            return

    image = None
    voice = config.default_voice
    
    should_send = False
    testing_limited = False
    
    # TODO STORE IMAGE FIRST INSTEAD OF JUST RAW DATA before processing with ocr

    # only capture window if targeted window
    if window and window.is_target():
        image = window.capture()
    else:
        print("Not the target window")

    if image is not None and image.size > 0:
        width, height = window.get_dimensions()

        # TODO only downscale when neccesary, a check? manually set per program?
        # TODO adjust window area selectors if downscaling,
        # image = downscale(image, width, height)

         # get name and raw text from the selections, None if the selections are not both set
        selection = grab_name_and_text_selections(image)

        # full window scan disabled: only scan when name and text regions are set
        if selection is None:
            pprint("No name/text regions set, skipping scan")
            return
        else:
            name, raw_text = selection
            voice = get_voice_for_name(name)

        text = process_ocr(raw_text)


        # TODO especially if getting spammed similar requests start checking hard and confirm if something wrong is going on then cooldown till selection change or other update or long cooldown, more intense duplicate checks and such


        if isinstance(text, str) and text.strip():
            with config.testing_lock:
                # TODO add config.tested and move other ones to config too so UI can update it
                if config.testing:
                    should_send = not config.tested
                    if should_send:
                        config.tested = True
                    else:
                        testing_limited = True
                else:
                    should_send = text != config.last_text

                if should_send:
                    config.last_text = text


        if should_send:
            print(f"TEXT SELECTED: {text}")
            config.duplicate = False
            pprint(f"SENDING", Color.GREEN)
            send(text.lower(), voice)
        elif testing_limited:
            pprint(f"TESTING LIMIT REACHED, SKIPPING 2", Color.ERROR)
            config.duplicate = True
        else:
            pprint("DUPLICATE OR EMPTY TEXT, SKIPPING")
            config.duplicate = True
            # TODO allow cycling between selections, as in first scan is selection 1, scan 2 selec 2 and loop, repeat
    else:
        print(f"No screenshot")




# Get text from passed image
@profiler.time_profile
def run_ocr(image, is_rgb=False):
    # convert screenshot to easyOCR compatible format
    if not is_rgb:
        image = image[:, :, :3][:, :, ::-1]


    # TODO change vertical reading per program, set that setting per program, others are way more vertical text
    # set ocr with larger margin of error to prevent scanned text order being messed up by letters like q or l
    result = reader.readtext(image, paragraph=True, x_ths=1000.0,
                           y_ths=0.1 #  prevents it from grouping across different vertical lines
    )
    # result = ocr.readtext(img_rgb)

    config.ocr_counter += 1 # TODO also do a calculation with -duplicate text so it stays accurate with audio_played
    # TODO differentiate between snipped ocrs and total all calls even with notihng found or duplicates, total ocr count and a "real" ones count
    print(f"ocr count: {config.ocr_counter}")

    all_text = ""

    # get all text of scanned image
    for (bbox, text) in result:
        all_text += text + " "

    return all_text

    # TODO finish
    fast = False
    # fast = True
    if fast:
        update_interval(calculate_interval(all_text))

        # print(all_text)
        return all_text

@profiler.time_profile
def grab_name_and_text_selections(screenshot):
    # if these selections have been set manually with keybinds or from the config then only scan and read those portions
    # read each selector once; window_handler may not have assigned them yet
    name_selector = getattr(config, "name_selector", None)
    text_selector = getattr(config, "text_selector", None)

    # a text region alone is enough when the user opted out of setting a name region
    if text_selector and (name_selector or config.name_optional):
        print("text SELECTED" if not name_selector else "name and text SELECTED")

        if name_selector:
            ns = name_selector
            name_crop = screenshot[
                ns["top"]: ns["top"] + ns["height"],
                ns["left"]: ns["left"] + ns["width"]
            ]

            raw_name = run_ocr(name_crop, True)

            # print(f'name selector: {name_selector}')
            # print(f'name_crop: {name_crop}')

            # remove brackets, common artifact characters, and all surrounding whitespace
            name = raw_name.replace('[', '').replace(']', '').strip() if raw_name else ""

            print(f'name: {name}')
        else:
            # no name region: the default voice is used, save nothing to crop
            name = ""
            name_crop = None
            print("no name region set, using default voice")

        ts = text_selector
        text_crop = screenshot[
            ts["top"]: ts["top"] + ts["height"],
            ts["left"]: ts["left"] + ts["width"]
        ]

        # text_crop = downscale(text_crop)
        text_crop = process_image(text_crop)

        text = run_ocr(text_crop, True)
        print(f'text: {text}')

        # save screenshots for debugging
        if config.debug and not config.duplicate:
            timestamp = time.strftime("%Y%m%d-%H%M%S")
            # TODO from config
            if name_crop is not None:
                cv2.imwrite(f"{config.window_captures_folder}/debug_name_crop_{timestamp}.png", name_crop)
            cv2.imwrite(f"{config.window_captures_folder}/debug_text_crop_{timestamp}.png", text_crop)


        return name, text
    else:
        print("NO name and text selected")
        return None # TODO check this none repalcement of 0,0 
        return 0, 0 # return 0 if name and text selectors not set instead of None in case they are set but still return no value/text


@staticmethod
def get_voice_for_name(name):
    # If recurring/repeated lines from same character return and reuuse pinned voice
    # TODO unset pinned voice after new character name comes in, one is detected 
    # if getattr(config, "pinned_voice", None):
    #     pprint("Getting pinned voice: ", pinned_voice)
    #     return config.pinned_voice
    
    clean_name = name.strip().lower() if name else ""
    print("Getting voice for:", clean_name)

    if not clean_name:
        # no name region: straight to the default voice
        return config.default_voice

    for character, voice in config.voice_map.items():
        if character.lower() == clean_name:
            print(f"Set {character}'s voice: {voice}")
            return voice

        #TODO just use VOICE_MAP.get(clean_name, default_voice)?

    return config.default_voice

mkb.set_autoplay_hook(start_processing)