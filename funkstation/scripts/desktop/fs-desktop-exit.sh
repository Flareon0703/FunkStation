#!/bin/bash
# FunkStation PoC: leave Desktop Mode and return to Gaming Mode.
# Equivalent to logging out of Plasma; the launcher then cleans up the
# container and EmulationStation regains the screen.
pkill -f '^/usr/bin/startplasma-waylan[d]' && echo "logout requested" || echo "Plasma is not running"
