from dataclasses import dataclass
import random

COLS = 9
ROWS = 5
DT = 0.2

PLANTS = {
    "sunflower": {"cost": 50, "hp": 300, "cd": 7.5, "sun_cd": 24.0},
    "peashooter": {"cost": 100, "hp": 300, "cd": 7.5, "dmg": 20, "fire_cd": 1.425},
    "repeater": {"cost": 200, "hp": 300, "cd": 7.5, "dmg": 40, "fire_cd": 1.425},
    "snow_pea": {"cost": 175, "hp": 300, "cd": 7.5, "dmg": 20, "fire_cd": 1.425, "slow": True},
    "wallnut": {"cost": 50, "hp": 4000, "cd": 30},
    "potato_mine": {"cost": 25, "hp": 300, "cd": 30, "arm_time": 14, "dmg": 1800},
}

ZOMBIES = {
    "normal": {"hp": 270, "speed": 1 / 4.7, "dps": 100, "cost": 1, "min_wave": 1},
    "conehead": {"hp": 640, "speed": 1 / 4.7, "dps": 100, "cost": 2, "min_wave": 2},
    "buckethead": {"hp": 1300, "speed": 1 / 4.7, "dps": 100, "cost": 4, "min_wave": 4},
}


@dataclass
class Plant:
    kind: str
    hp: float
    timer: float = 0.0
    armed: bool = False


@dataclass
class Zombie:
    kind: str
    hp: float
    row: int
    x: float
    speed: float
    dps: float
    slow_timer: float = 0.0


#                                                                   выход  ряд  имя
def generate_waves(seed: int = 42, num_waves: int = 10) -> list[tuple[float, int, str]]:
    rng = random.Random(seed)
    waves = []
    t = 18.0
    for wave_num in range(1, num_waves + 1):
        is_flag = wave_num % 10 == 0
        points = wave_num // 3 + 1
        if is_flag:
            points = int(points * 2.5)
        while points > 0:
            can = [
                name
                for name in ZOMBIES
                if ZOMBIES[name]["cost"] <= points and ZOMBIES[name]["min_wave"] <= wave_num
            ]
            row = rng.randint(0, ROWS - 1)
            spawn_t = t + rng.uniform(0, 4)
            name = rng.choice(can)
            waves.append((spawn_t, row, name))
            points -= ZOMBIES[name]["cost"]
        t += rng.randint(25, 31)
    waves.sort()
    return waves


class PvZSim:
    def __init__(self):
        self.reset()

    def reset(self):
        self.t = 0.0
        self.zombie_idx = 0
        self.plan_idx = 0
        self.sun = 50
        self.sky_sun_timer = 10.0
        self.zombies: list[Zombie] = []
        self.lost = False
        self.grid: list[list[Plant | None]] = [[None] * COLS for _ in range(ROWS)]
        self.kills = 0
        self.cooldowns = {name: 0.0 for name in PLANTS}

    def can_plant(self, row: int, col: int, kind: str) -> bool:
        if not (0 <= row < ROWS and 0 <= col < COLS):
            return False
        if self.grid[row][col] is not None:
            return False
        if self.sun < PLANTS[kind]["cost"]:
            return False
        if self.cooldowns[kind] > 0:
            return False
        return True

    def plant(self, row: int, col: int, kind: str):
        data = PLANTS[kind]
        self.sun -= data["cost"]
        self.cooldowns[kind] = data["cd"]
        if kind == "sunflower":
            timer = 7.0
        elif kind == "potato_mine":
            timer = float(data["arm_time"])
        else:
            timer = 0.0
        self.grid[row][col] = Plant(kind, data["hp"], timer)

    def run(self, plan: list[tuple[int, int, str]], seed: int = 42) -> dict:
        self.reset()
        waves = generate_waves(seed=seed)
        while self.step(plan, waves):
            pass

        return {
            "won": not self.lost,
            "kills": self.kills,
            "total_zombies": len(waves),
            "time": round(self.t, 1),
            "sun_left": self.sun,
            "planted": self.plan_idx,
        }

    def step(
        self,
        plan: list[tuple[int, int, str]],
        waves: list[tuple[float, int, str]],
    ) -> bool:
        self.t += DT
        self.sky_sun_timer -= DT
        if self.sky_sun_timer <= 0:
            self.sun += 25
            self.sky_sun_timer = 10.0

        for k in self.cooldowns:
            if self.cooldowns[k] > 0:
                self.cooldowns[k] = max(0.0, self.cooldowns[k] - DT)

        # Спавн зомби
        while self.zombie_idx < len(waves) and waves[self.zombie_idx][0] <= self.t:
            _, row, name = waves[self.zombie_idx]
            data = ZOMBIES[name]
            self.zombies.append(Zombie(name, data["hp"], row, 10.0, data["speed"], data["dps"]))
            self.zombie_idx += 1

        # Простой бот: сажает растения строго по списку plan
        while self.plan_idx < len(plan):
            row, col, kind = plan[self.plan_idx]
            if self.grid[row][col] is not None:
                self.plan_idx += 1
                continue
            if self.can_plant(row, col, kind):
                self.plant(row, col, kind)
                self.plan_idx += 1
            else:
                break

        # Действия растений
        for r in range(ROWS):
            row_zombies = [z for z in self.zombies if z.row == r and z.hp > 0]
            for c in range(COLS):
                p = self.grid[r][c]
                if p is None:
                    continue
                data = PLANTS[p.kind]

                if p.kind == "sunflower":
                    p.timer -= DT
                    if p.timer <= 0:
                        self.sun += 25
                        p.timer = data["sun_cd"]

                elif p.kind == "potato_mine":
                    if not p.armed:
                        p.timer -= DT
                        if p.timer <= 0:
                            p.armed = True
                    else:
                        if any(abs(c - z.x) <= 0.32 for z in row_zombies if z.hp > 0):
                            for z in row_zombies:
                                if z.hp > 0 and abs(c - z.x) <= 0.5:
                                    z.hp -= data["dmg"]
                            self.grid[r][c] = None

                elif "fire_cd" in data:
                    p.timer -= DT
                    if p.timer <= 0:
                        targets = [z for z in row_zombies if z.hp > 0 and z.x >= c]
                        if targets:
                            target = min(targets, key=lambda z: z.x)
                            target.hp -= data["dmg"]
                            if data.get("slow"):
                                target.slow_timer = 10.0
                            p.timer = data["fire_cd"]

        # Убираем убитых зомби
        alive_zombies = []
        for z in self.zombies:
            if z.hp <= 0:
                self.kills += 1
            else:
                alive_zombies.append(z)
        self.zombies = alive_zombies

        # Движение и укусы зомби
        for z in self.zombies:
            if z.slow_timer > 0:
                z.slow_timer = max(0.0, z.slow_timer - DT)

            col = int(z.x)
            plant = self.grid[z.row][col] if 0 <= col < COLS else None
            slow_mult = 0.5 if z.slow_timer > 0 else 1.0

            if plant and z.x <= col + 0.9:
                plant.hp -= z.dps * slow_mult * DT
                if plant.hp <= 0:
                    self.grid[z.row][col] = None
            else:
                z.x -= z.speed * slow_mult * DT
                if z.x <= 0:
                    self.lost = True
                    break

        all_spawned = self.zombie_idx >= len(waves)
        if self.lost or (all_spawned and not self.zombies):
            return False
        return True

if __name__ == "__main__":
    plan = [
        (0, 0, "sunflower"),
        (1, 0, "sunflower"),
        (2, 0, "sunflower"),
        (3, 0, "sunflower"),
        (4, 0, "sunflower"),
        (0, 1, "peashooter"),
        (1, 1, "peashooter"),
        (2, 1, "peashooter"),
        (3, 1, "peashooter"),
        (4, 1, "peashooter"),
        (0, 2, "snowpea"),
        (1, 2, "snowpea"),
        (2, 2, "snowpea"),
        (3, 2, "snowpea"),
        (4, 2, "snowpea"),
        (0, 3, "wallnut"),
        (1, 3, "wallnut"),
        (2, 3, "wallnut"),
        (3, 3, "wallnut"),
        (4, 3, "wallnut"),
    ]
    sim = PvZSim()
    result = sim.run(plan, seed=42)
    print(result)