# The Legend of Zelda: Full Score

**NES sound fix: sound effects no longer cut out the music.**

In the original *Legend of Zelda*, many sound effects (hitting enemies, picking up rupees, the low-health beep and more) borrow one of the two square-wave channels the music uses, so part of the music drops out every time one plays.

**Full Score** converts the game to the MMC5 mapper and plays those effects on the MMC5's two extra square channels. The music now plays in full under every effect. The effects, the music and the game are otherwise unchanged.

![Title screen](screenshots/title.png) ![Gameplay](screenshots/gameplay.png)

## Downloads

| Patch | Apply to |
|---|---|
| [`Zelda 1 Full Score 1.0.ips`](patches/Zelda%201%20Full%20Score%201.0.ips) | The Legend of Zelda (USA), first release (PRG0) |
| [`Zelda 1 Redux Full Score Addendum 1.0.ips`](patches/Zelda%201%20Redux%20Full%20Score%20Addendum%201.0.ips) | [The Legend of Zelda Redux](https://github.com/ShadowOne333/The-Legend-of-Zelda-Redux) 3.3.3, with any of its optional patches |

Patch with any IPS patcher (Floating IPS, Lunar IPS, RomPatcher.js). **No ROMs are provided.**

### Vanilla patch: base ROM

`Legend of Zelda, The (USA).nes` (PRG0, **not** Rev 1)

| | CRC32 | SHA-1 |
|---|---|---|
| Base, without header | `3FE272FB` | `a12d74c73a0481599a5d832361d168f4737bbcf6` |
| Patched, with header | `78A3812B` | `8d66e109f124ee06e53426e0111fb30bdb04da1e` |

The ROM needs its 16-byte iNES header (any iNES or NES 2.0 header works; the patch writes its own).

### Redux addendum

Build Redux 3.3.3 as usual (`Zelda1_Redux.bps` on the US PRG0 ROM), then apply the addendum like any other Redux optional patch. The order doesn't matter. It was checked against all 34 Redux 3.3.3 optional patches, including the audio options: none of them touch the code the addendum changes.

## What changed

- Mapper converted from MMC1 to MMC5. Only the bank-switching routines and startup code were rewritten (and, for Redux, its animated-tile bank switching, using 32 KB of CHR-RAM).
- Sound effects that used square channel 1 or 2 now play on MMC5 square 1 or 2.
- The music no longer silences a square channel while an effect plays.
- Pausing, and anything that stops the music, also silences the MMC5 squares.
- Small side-effect fix: some effects used to reset the base pitch the music bends from, which could leave the music slightly off pitch afterwards. That no longer happens.

Not changed: noise-channel effects, sampled sounds, the triangle channel, and item/Triforce fanfares (the game stops the music for those on purpose).

## Requirements

The moved effects need **MMC5 expansion audio**: Mesen, FCEUX, Nestopia and similar emulators, the Analogue Nt Mini Noir (jailbreak), and the MiSTer / Analogue Pocket openFPGA NES cores. On a console without expansion audio the game plays normally, but the moved effects are silent.

The Redux addendum also needs MMC5 with 32 KB of CHR-RAM for Redux's animated tiles. If a system provides less, Redux's own startup check turns the animation off and the game still plays.

## Testing

- **Lockstep:** the original and patched game run side by side on an emulated 6502 with identical input. Graphics writes, bank switching, sound writes and save data (and, for Redux, all 32 KB of graphics RAM) are identical across tens of thousands of frames of play.
- **Effect matrix:** every square-channel effect played over every song (including Redux's dungeon themes and audio options). The music is identical to the song with no effect, and each effect is identical to the original's.
- **Real hardware:** Analogue Nt Mini Noir (jailbreak): vanilla patch, gameplay, saves and audio. MMC5 squares play at the same level as the NES squares. Redux addendum: played through Level 1 including the boss; music uninterrupted throughout.

The `tools/` folder has the Python scripts used to build and test the patches (require `pip install py65`). They read ROMs you supply; none are included.

## Credits

- **NeonStreetlight**: concept, hardware testing
- Made with the help of **Claude** (Anthropic): disassembly, patches, test tools
- *The Legend of Zelda Redux*: ShadowOne333 and contributors
- MMC5 documentation: [NESdev Wiki](https://www.nesdev.org/wiki/MMC5)

*The Legend of Zelda* is © Nintendo. This project distributes patches only.
