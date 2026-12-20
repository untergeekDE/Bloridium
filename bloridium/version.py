"""Single source of truth for the Bloridium version.

Used by pyproject.toml (dynamic version), the CLI (--version), the web app
(UI title, report.json, MANIFEST.md) and the matcher labels. Kept free of
imports so the web app can read it without loading the package.
"""

__version__ = "0.8.1"  # 2026-12-08: KeyboardOctOffset=4.0 (+1 oct, Blofeld/Iridium base-octave
# compensation, verified live E010@209); neutral mod amounts (64) no longer emit matrix
# rows (phantom-modulation fix); envelope AttackCurve RC->Lin + FreeEnv3; QUIR timing fixes
# (delayed-response handling, PID disk cache in tune_sound.py)
# 0.8.0 (2026-12): 5-slot FX chain (signal-flow order Drive->Mod->Delay->Reverb),
# Triple FX expansion (Drive+Chorus+S&H via DF Bit Crusher), tune_sound.py QUIR tuning tool
# 0.7.8 (2026-12-06): Filter-N-Mod non-wheel rows 0.105 scale (user ear 8%); LFO speed re-anchors raw 35/50/58
# 0.7.7 (2026-12-06): wheel rows back to uniform 1/4 (ear verdict; 0.7.6's cutoff 1/16 was inaudible)
# 0.7.6 (2026-12-06): wheel-cutoff matrix rows 1/16; LFOx{MW,Press} product form A=0.5 + CA scale (phantom vibrato fix)
# 0.7.5 (2026-12-06): Modifier products -> exact matrix Ctrl product rows (E048); fallback Source A
# 0.7.4 (2026-12-02): LFO byte split - Clocked -> LfoNSync (tempo), Sync -> LfoNGlobal (shared LFO)
# 0.7.3 (2026-12-02): Wheel rows quartered + ctrl amount -25% (bipolar param; 0.7.1's 0.25 read -50%)
# 0.7.2 (2026-12-02): DF-env row carries the represented filter's env amount (E073; ear anchor +43 -> +76%)
# 0.7.1 (2026-12-02): A/B fixes E001/E050/E086 - ctrl 25%, warp 24%, comb-first routing, noise level sqrt
# 0.7.0 (2026-12-01): arpeggiator Phase 1 (TODO.md §2) - all arp enum keys always written (P4)
# 0.6.7 (2026-11-26): filter env amount back to norm(raw) (ear over score)
# Converter code unchanged 0.5.3..0.6.7 (A1/A2/A3/A4/A7a), before that 0.5.1/0.5.2
