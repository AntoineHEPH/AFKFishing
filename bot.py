# bot.py
import mss
import cv2
import numpy as np
import json
import time
import random
from pynput import keyboard
import pydirectinput
import pygetwindow as gw
from detection import find_green_zones, find_anchor_by_gold, AnchorTracker

pydirectinput.PAUSE = 0


class FishingBot:
    # === Config ajustable ===
    CAST_TIMEOUT = 160.0  # Temps max d'attente d'un poisson (secondes)
    BAR_GONE_DELAY = 0.5  # Confirmation que la barre a vraiment disparu
    RECAST_MIN = 0.05  # Délai min avant de relancer (post-hit)
    RECAST_MAX = 0.2  # Délai max avant de relancer (post-hit)
    CLICK_COOLDOWN = 0.2  # Anti-double-clic dans le minigame
    LATENCY_COMPENSATION = 0.08  # Anticipation en secondes (compense la latence)
    HIT_MARGIN = 0.05  # Marge de tolérance autour des zones vertes
    SMALL_ZONE_THRESHOLD = 20  # En dessous, mode précision (pas d'anticipation)
    VELOCITY_CAP = 500  # Cap pour éviter de sur-anticiper
    MIN_HISTORY_FOR_HIT = 2  # Frames mini avant d'autoriser un hitf
    FOCUS_DELAY = 0.4  # Délai après bascule du focus vers Minecraft

    def __init__(self):
        with open("region.json") as f:
            self.region = json.load(f)

        self.tracker = AnchorTracker()
        self.running = False
        self.last_click = 0
        self.click_count = 0
        self.cast_count = 0

        # États
        self.state = "WAITING_FOR_BAR"
        self.no_bar_since = None
        self.last_cast = 0
        self.recast_delay = 0

    def focus_minecraft(self):
        """Donne le focus à la fenêtre Minecraft. Retourne True si OK."""
        try:
            mc_windows = [w for w in gw.getAllWindows()
                          if 'minecraft' in w.title.lower()]
            if not mc_windows:
                print("  ⚠ Minecraft introuvable - vérifie que le jeu est lancé")
                return False

            window = mc_windows[0]

            # Si la fenêtre est minimisée, on la restaure
            if window.isMinimized:
                window.restore()

            window.activate()
            time.sleep(self.FOCUS_DELAY)
            print(f"  Focus → {window.title}")
            return True
        except Exception as e:
            print(f"  ⚠ Erreur focus: {e}")
            return False

    def human_click(self):
        """Appuie F pour viser la zone verte."""
        time.sleep(random.uniform(0.01, 0.04))
        pydirectinput.keyDown('f')
        time.sleep(0.05)
        pydirectinput.keyUp('f')
        self.click_count += 1

    def cast_rod(self):
        """Appuie F pour lancer/relancer la canne."""
        pydirectinput.keyDown('f')
        time.sleep(0.05)
        pydirectinput.keyUp('f')
        self.cast_count += 1
        self.last_cast = time.time()

    def _estimate_velocity(self):
        """Vitesse moyennée sur les 4 dernières frames pour stabilité."""
        history = self.tracker.history
        if len(history) < 2:
            return 0

        recent = history[-4:]
        velocities = []
        for i in range(1, len(recent)):
            t1, x1 = recent[i - 1]
            t2, x2 = recent[i]
            dt = t2 - t1
            if dt > 0.001:
                velocities.append((x2 - x1) / dt)

        return sum(velocities) / len(velocities) if velocities else 0

    def should_click(self, anchor_raw, anchor_predicted, green_zones):
        debug = {"velocity": 0, "future": None, "mode": "none"}

        if not green_zones:
            return False, debug

        # === Cas spécial : ancre invisible mais prédiction dans une zone ===
        # L'ancre disparaît typiquement quand elle est sur le vert (blending)
        # → c'est un signal positif fort
        if anchor_raw is None and anchor_predicted is not None:
            for green in green_zones:
                if green[0] <= anchor_predicted <= green[1]:
                    debug["mode"] = "invisible"
                    debug["future"] = anchor_predicted
                    return True, debug

        anchor = anchor_raw if anchor_raw is not None else anchor_predicted
        if anchor is None:
            return False, debug

        if len(self.tracker.history) < self.MIN_HISTORY_FOR_HIT:
            return False, debug

        velocity = self._estimate_velocity()
        debug["velocity"] = velocity

        for green in green_zones:
            zone_width = green[1] - green[0]

            if zone_width < self.SMALL_ZONE_THRESHOLD:
                future_anchor = anchor
                margin = 0
                mode = "precision"
            else:
                capped_velocity = max(min(velocity, self.VELOCITY_CAP),
                                      -self.VELOCITY_CAP)
                future_anchor = anchor + capped_velocity * self.LATENCY_COMPENSATION
                margin = zone_width * self.HIT_MARGIN
                mode = "predict"

            debug["future"] = int(future_anchor)
            debug["mode"] = mode

            zone_min = green[0]
            zone_max = green[1] + margin

            if zone_min <= anchor <= zone_max:
                return True, debug

            if zone_min <= future_anchor <= zone_max:
                if anchor < zone_min and velocity > 0:
                    return True, debug
                if anchor > zone_max and velocity < 0:
                    return True, debug

        return False, debug

    def run(self):
        print("=" * 50)
        print("FishingBot prêt")
        print("F8     : démarrer/arrêter")
        print("F9     : quitter")
        print("=" * 50)
        print("Avant de lancer: aie ta canne en main et vise l'eau.")
        print("Le bot va focus Minecraft + lancer la canne au démarrage.")
        print("=" * 50)

        def on_press(key):
            if key == keyboard.Key.f8:
                self.running = not self.running
                if self.running:
                    # Donne le focus à Minecraft avant de commencer
                    if not self.focus_minecraft():
                        # Échec du focus → on désactive
                        self.running = False
                        print(">>> Bot OFF (focus échoué)")
                        return

                    self.state = "WAITING_FOR_BAR"
                    self.no_bar_since = None
                    self.recast_delay = random.uniform(0.2, 0.6)
                    self.last_cast = time.time() - 999  # force un cast immédiat
                state = "ON" if self.running else "OFF"
                print(f"\n>>> Bot {state} | hits: {self.click_count} | "
                      f"casts: {self.cast_count}")
            elif key == keyboard.Key.f9:
                print(f"\nArrêt. hits: {self.click_count} | "
                      f"casts: {self.cast_count}")
                return False

        listener = keyboard.Listener(on_press=on_press)
        listener.start()

        with mss.mss() as sct:
            while listener.is_alive():
                if not self.running:
                    time.sleep(0.05)
                    continue

                now = time.time()
                img = np.array(sct.grab(self.region))
                img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

                green_zones = find_green_zones(img_bgr)
                anchor_raw = find_anchor_by_gold(img_bgr)
                self.tracker.update(anchor_raw, now)
                anchor_predicted = self.tracker.predict(now)

                # === Machine à états ===

                if self.state == "WAITING_FOR_BAR":
                    if green_zones:
                        self.state = "FISHING"
                        self.no_bar_since = None
                        wait_time = now - self.last_cast
                        print(f"  Barre détectée après {wait_time:.1f}s "
                              f"({len(green_zones)} zone(s) verte(s))")
                    elif now - self.last_cast > self.CAST_TIMEOUT:
                        print(f"  Timeout ({self.CAST_TIMEOUT}s), recast...")
                        self.cast_rod()

                elif self.state == "FISHING":
                    if green_zones:
                        self.no_bar_since = None
                        click, dbg = self.should_click(
                            anchor_raw, anchor_predicted, green_zones)
                        if click:
                            if now - self.last_click > self.CLICK_COOLDOWN:
                                self.human_click()
                                self.last_click = now
                                anchor = anchor_raw or anchor_predicted
                                print(f"  HIT! anchor={anchor} "
                                      f"future={dbg['future']} "
                                      f"vel={dbg['velocity']:.0f}px/s "
                                      f"mode={dbg['mode']} zones={green_zones}")
                    else:
                        if self.no_bar_since is None:
                            self.no_bar_since = now
                        elif now - self.no_bar_since > self.BAR_GONE_DELAY:
                            print(f"  Pêche terminée.")
                            self.state = "RECASTING"
                            self.recast_delay = random.uniform(
                                self.RECAST_MIN, self.RECAST_MAX)
                            self.last_cast = now

                elif self.state == "RECASTING":
                    if now - self.last_cast > self.recast_delay:
                        print(f"  Relance de la canne (#{self.cast_count + 1})")
                        self.cast_rod()
                        self.state = "WAITING_FOR_BAR"

                time.sleep(0.01)


if __name__ == "__main__":
    FishingBot().run()