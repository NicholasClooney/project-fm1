"""The flasher page, derived from phase3/index.html so the sector protocol stays in one place."""
from pathlib import Path

SOURCE = Path("wifi/phase3/index.html")


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"unexpected phase3 page text: {old[:40]}")
    return text.replace(old, new)


def page(write):
    t = SOURCE.read_text()
    banner = "FM-1 / WRITES FLASH" if write else "FM-1 / DRY RUN, WRITES NOTHING"
    intro = ("Choose the Tidepool Sleep 3 .fwsc. Confirming ERASES and REWRITES the firmware range "
             "0x4000 to 0x93000 of this FM-1. A failed or interrupted write leaves a partial "
             "image: upload again to repair it."
             if write else
             "Choose the Tidepool Sleep 3 .fwsc. This reads the FM-1's flash and reports what "
             "would change. Nothing is erased or written.")
    t = replace(t, "<title>FM-1 · Install simulation</title>", "<title>FM-1 · Flasher</title>")
    t = replace(t, "<strong>FM-1 / SIMULATION ONLY</strong>", f"<strong>{banner}</strong>")
    t = replace(t, "<h1>Rehearse an install</h1>", "<h1>Flash Tidepool Sleep 3</h1>")
    t = replace(t, "<p>Choose a synthetic .fwsc only. This changes a mock array in RAM. No hardware is connected.</p>",
                f"<p>{intro}</p>")
    t = replace(t, 'aria-label="Synthetic package"', 'aria-label="Firmware package"')
    t = replace(t, "Confirm simulation</button>",
                ("Confirm: erase and write flash" if write else "Confirm dry run") + "</button>")
    t = replace(t, "const key=location.hash.slice(1)",
                f"const key=location.hash.slice(1)\nconst WRITE={'true' if write else 'false'}")
    # A page and a device from different builds must never talk: the reply names its mode.
    t = replace(t, "const {first,count,id}=plan\n  if(![first,count,id]",
                "const {first,count,id,dry}=plan\n  if(dry===WRITE)throw Error()\n  if(![first,count,id]")
    t = replace(t, "'Checked mock range 0x4000 to 0x'", "'Checked firmware range 0x4000 to 0x'")
    t = replace(t, "'Simulation complete. All '+count+' sectors verified.'",
                ("'Done. All '+count+' sectors written and verified. Erased '+last.erased+'.'" if write else
                 "'Dry run done. '+last.erased+' of '+count+' sectors would be rewritten. Nothing was written.'"))
    t = replace(t, "const ack=await post(", "const ack=last=await post(")
    t = replace(t, "let plan\n", "let plan,last\n")
    t = replace(t, "message.textContent=bar.value+' / '+count+' sectors verified'",
                "message.textContent=bar.value+' / '+count+(WRITE?' sectors written and verified':' sectors checked')")
    t = replace(t, "if(ack.done!==(i+1===count))throw Error()",
                "if(ack.done!==(i+1===count)||ack.denied!==0)throw Error()")
    return t


if __name__ == "__main__":
    import sys
    sys.stdout.write(page("--write" in sys.argv))
