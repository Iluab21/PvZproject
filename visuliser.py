import pygame
from sim import COLS, ROWS, PvZSim, DT, generate_waves, PLANTS, Zombie, Plant
from train_bot import make_bot
import os
import json

SPRITES: dict[str, pygame.Surface] = {}
with open("gen100.json") as f:
    bot = make_bot(json.load(f))
waves = generate_waves(42)
def load_sprites():
    sizes = {
        "sunflower": (76, 76),
        "peashooter": (76, 76),
        "repeater": (76, 76),
        "snow_pea": (76, 76),
        "wallnut": (76, 76),
        "potato_mine": (76, 76),
        "zombie": (60, 90),
        "cone":(40,40),
        "bucket":(40,40),
    }
    for name, size in sizes.items():
        path = os.path.join("./assets", f"{name}.png")
        if os.path.exists(path):
            img = pygame.image.load(path).convert_alpha()
            img = pygame.transform.smoothscale(img, size)
            SPRITES[name] = img
        else:
            print(f"file {path} not found")


def draw_plant(screen: pygame.Surface, p:Plant, r:int, c:int):
    cx = GRID_X + c * CELL_W + CELL_W // 2
    cy = GRID_Y + r * CELL_H + CELL_H // 2
    sprite = SPRITES.get(p.kind)
    if not sprite: return
    screen.blit(sprite, sprite.get_rect(center=(cx, cy)))


def draw_zombie(screen:pygame.Surface, z:Zombie):
    cx = int(GRID_X + z.x * CELL_W)
    cy = GRID_Y + z.row * CELL_H
    body = SPRITES.get("zombie")
    if body:
        screen.blit(body, body.get_rect(center=(cx, cy+45)))
        if z.hp > 270:
            hat = None
            if z.kind == "conehead":
                hat = SPRITES["cone"]
            elif z.kind == "buckethead":
                hat = SPRITES["bucket"]
            if hat is not None:
                screen.blit(hat, hat.get_rect(center=(cx - 5, cy - 5)))


class VisualPea:
    def __init__(self, row:int, x:float, target_x:float, slow:bool=False):
        self.row = row
        self.x = x
        self.slow = slow
        self.target_x = target_x
        self.speed = 10
    def update(self, dt_sim:float) -> bool:
        self.x += self.speed * dt_sim
        return self.x < self.target_x # пока не долетела


class VisualSun:
    def __init__(self, x:int, y:int):
        self.x = x
        self.y = y
        self.life = 1.0
    def update(self, dt_sim:float) -> bool:
        self.y -= 40 * dt_sim
        self.life -= dt_sim
        return self.life > 0


CELL_W = 90
CELL_H = 100
GRID_X = 60
GRID_Y = 90
WIDTH = GRID_X + COLS * CELL_W + 60
HEIGHT = GRID_Y + ROWS * CELL_H + 60
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
clock = pygame.time.Clock()

sim = PvZSim()
PLANT_COLORS = {
    "sunflower": (255, 200, 50),
    "peashooter": (70, 220, 80),
    "repeater": (40, 200, 40),
    "snow_pea": (200, 200, 200),
    "wallnut": (100, 100, 100),
    "potato_mine": (160, 100, 50),
}
peas = []
suns = []
font = pygame.font.SysFont("consolas", 20, bold=True)
sim_accum = 0

running = True
finished = False
load_sprites()
while running:

    dt_real = clock.tick(60) / 100
    if not finished:
        sim_accum += dt_real
        while sim_accum >= DT:
            prev_timers = {
                (r, c): sim.grid[r][c].timer
                for r in range(ROWS)
                for c in range(COLS)
                if sim.grid[r][c] is not None
            }
            prev_sky = sim.sky_sun_timer
            prev_zombies = [(z.row, z.x) for z in sim.zombies]
            action = bot(sim)
            if action is not None:
                row, col, kind = action
                if sim.can_plant(row, col, kind):
                    sim.plant(row, col, kind)

            if not sim.step(waves):
                finished = True
                
            sim_accum -= DT
            if sim.sky_sun_timer > prev_sky:
                suns.append(VisualSun(GRID_X + 350, GRID_Y + 30))
            for r in range(ROWS):
                for c in range(COLS):
                    p = sim.grid[r][c]
                    old_t = prev_timers.get((r, c))
                    if p is None or old_t is None:
                        continue
                    if p.timer > old_t + 0.01:
                        if p.kind == "sunflower":
                            cx = GRID_X + c * CELL_W + CELL_W // 2
                            cy = GRID_Y + r * CELL_H + CELL_H // 2
                            suns.append(VisualSun(cx, cy))
                        elif "fire_cd" in PLANTS[p.kind]:
                            targets = [zx for zr, zx in prev_zombies if zr == r and zx >= c]
                            target_x = min(targets) if targets else c + 1
                            is_slow = p.kind == "snow_pea"
                            peas.append(VisualPea(r, c + 0.5, target_x, is_slow))
                            if p.kind == "repeater":
                                peas.append(VisualPea(r, c + 0.2, target_x, False))
    peas = [p for p in peas if p.update(dt_real)]
    suns = [s for s in suns if s.update(dt_real)]
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
    screen.fill((25,25,25))
    hud = font.render(f"SUN: {sim.sun}    KILLS:{sim.kills}/{len(waves)}", True, (255,255,255))
    screen.blit(hud, (25, 25))
    for r in range(ROWS):
        for c in range(COLS):
            if (r + c) % 2 == 0:
                color = (10, 200, 10)
            else:
                color = (20, 150, 20)
            pygame.draw.rect(screen, color, (GRID_X + c * CELL_W, GRID_Y + r * CELL_H, CELL_W, CELL_H))
            p = sim.grid[r][c]
            if p:
                draw_plant(screen, p, r, c)
    for z in sim.zombies:
        draw_zombie(screen, z)
        
    for p in peas:
        px = int(GRID_X + p.x * CELL_W)
        py = GRID_Y + p.row * CELL_H + CELL_H // 2
        if p.slow:
            color = (120, 255, 255)
        else:
            color = (120, 255, 100)
        pygame.draw.circle(screen, color, (px, py), 8)
    for s in suns:
        pygame.draw.circle(screen, (255, 200, 50), (s.x, s.y), 16)
    pygame.display.flip()

pygame.quit()