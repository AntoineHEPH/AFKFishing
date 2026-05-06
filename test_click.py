# test_key.py
import pydirectinput
import time

print("Tu as 5s pour alt-tab vers Minecraft, canne en main, viser l'eau...")
time.sleep(5)
print("F!")
pydirectinput.keyDown('f')
time.sleep(0.05)
pydirectinput.keyUp('f')
print("Fini.")