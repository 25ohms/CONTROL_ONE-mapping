# color_out_callbacks — Script CHOP
# Maps controlone_logic + mapping_csv -> exact MIDI LED channels (ch1nXX)
# Idle: pads/scenes show their base color; Selected: they blink using a clock.

import math

STATE_CHOP = 'controlone_logic'    # <-- your logic CHOP
MAP_DAT    = 'mapping_csv'         # <-- CSV: param, channel, color, active
BLINK_CHOP = 'blink_clock'         # <-- optional: a CHOP that outputs 0/1; else we use internal clock
BLINK_HZ   = 2.0                   # internal blink rate (if no blink CHOP)

MOVEMENT_COLORS = [40]*9              # all pads = 40
STROBE_COLORS   = [70]*9              # all pads = 70
HUE_COLORS      = [10,20,30,40,50,60,70,80,90]  # stepped hue

# ---------- helpers ----------
def _logic():
    return op(STATE_CHOP)

def L(name, cast=int, default=0):
    c = _logic().chan(name) if _logic() else None
    if not c: return cast(default)
    try: return cast(c.eval())
    except: return cast(default)

def load_mapping():
    """param -> {channel(str), color(int), active(bool)}"""
    d = op(MAP_DAT)
    cols = {d[0,c].val:c for c in range(d.numCols)}
    items = {}
    for r in range(1, d.numRows):
        param   = d[r, cols['param']].val.strip()
        channel = d[r, cols['channel']].val.strip()
        color   = int(float(d[r, cols['color']].val or 0))
        active  = d[r, cols['active']].val.strip().lower() in ('1','true','yes','1.0')
        # Guard: channel must look like ch1nNN
        if not channel.startswith('ch'):
            continue
        items[param] = {'channel':channel,'color':color,'active':active}
    return items

def blink_gate():
    """
    Returns 0 or 1.
    If a CHOP named BLINK_CHOP exists:
        - uses its first channel's current sample (thresholded > 0.5)
    Else:
        - uses an internal 2 Hz square wave.
    """
    b = op(BLINK_CHOP)
    if b and b.numChans > 0:
        try:
            return 1 if b[0][0] > 0.5 else 0
        except:
            pass
    # internal square wave gate
    return 1 if math.sin(2*math.pi*BLINK_HZ*absTime.seconds) >= 0 else 0

def put(scriptOp, chan_name, val):
    ch = scriptOp.appendChan(chan_name)
    ch[0] = val

# ---------- main ----------
def onCook(scriptOp):
    scriptOp.clear()
    m = load_mapping()
    logic = _logic()
    if not logic or not m:
        return

    # 0) Safety: detect duplicate channel assignments in CSV (can cause cross-talk)
    #    We'll warn once per cook if duplicates found.
    chan_to_params = {}
    for p, row in m.items():
        chan_to_params.setdefault(row['channel'], []).append(p)
    dupes = [c for c, ps in chan_to_params.items() if len(ps) > 1]
    if dupes:
        debug("[color_out] WARNING: duplicate channel(s) in CSV: " + ", ".join(dupes))
        # We do not early-return; we still output, but you should fix the CSV.

    # 1) Read logic
    movemode   = int(L('movement'))
    strobemode = int(L('strobe'))
    huemode    = int(L('hue'))
    move_idx   = int(L('move_idx'))
    strobe_idx = int(L('strobe_idx'))
    hue_idx    = int(L('hue_idx'))
    scene_idx  = int(L('scene'))

    # Decide which (if any) pad is selected for blinking
    active_mode = None
    sel_idx = 0
    if movemode:
        active_mode, sel_idx = 'movement', move_idx
    elif strobemode:
        active_mode, sel_idx = 'strobe', strobe_idx
    elif huemode:
        active_mode, sel_idx = 'hue', hue_idx

    clock_val = op('clock')[0]
    #print(clock_val)

    # PADS p1..p9
    for i in range(1, 10):
        key = f'p{i}'
        row = m.get(key)
        if not row:
            continue
        chan = row['channel']
        base_col = row['color']

        if movemode:
            col = MOVEMENT_COLORS[i-1]
        elif strobemode:
            col = STROBE_COLORS[i-1]
        elif huemode:
            col = HUE_COLORS[i-1]
        else:
            col = base_col

        #col  = row['color']
        is_selected = (active_mode is not None and sel_idx == i)
        val = col if not is_selected else int(col * clock_val)
        put(scriptOp, chan, val)

    # SCENES b1..b32
    for i in range(1, 33):
        key = f'b{i}'
        row = m.get(key)
        if not row:
            continue
        chan = row['channel']
        col  = row['color']
        is_active = (scene_idx == i)
        val = col if not is_active else int(col * clock_val)
        put(scriptOp, chan, val)

    # 4) Mode buttons — light when active (their CSV color), else off
    for name, state in (('movement', movemode),
                        ('strobe',   strobemode),
                        ('hue',      huemode)):
        row = m.get(name)
        if not row: continue
        put(scriptOp, row['channel'], row['color'] if state else 0)

    # 5) White / Black / UV — on/off (exclusive already handled in logic_events)
    for name in ('white','black','uv'):
        row = m.get(name)
        if not row: continue
        put(scriptOp, row['channel'], 127 if int(L(name)) == 1 else 0)

    # 6) Play/Pause and BPM Tap — on/off (BPM flashing later)
    if 'play_pause' in m:
        put(scriptOp, m['play_pause']['channel'], 127 * clock_val if int(L('play_pause')) == 1 else 0)
    if 'bpm_tap' in m:
        put(scriptOp, m['bpm_tap']['channel'], 127 if int(L('bpm_tap')) == 1 else 0)
    if 'shift' in m:
        put(scriptOp, m['shift']['channel'], 127 if int(L('shift')) == 1 else 0)

    return
