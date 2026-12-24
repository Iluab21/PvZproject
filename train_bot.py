import random
from sim import PvZSim, ROWS, COLS, PLANTS
import json
from typing import Callable

PLANT_NAMES = list(PLANTS.keys())
LEN = 35
NUM_FEATURES = 10
WEIGHTS_LEN = len(PLANT_NAMES) * NUM_FEATURES + 1
sim = PvZSim()


def make_bot(weights: list[float]) -> Callable[[PvZSim], tuple[int, int, str] | None]:
    wait_threshold = weights[-1]
    def bot(s:PvZSim) -> tuple[int, int, str] | None:
        available = []
        for i, name in enumerate(PLANTS):
            if s.sun >= PLANTS[name]["cost"] and s.cooldowns[name] <= 0:
                available.append(i)
        if not available: 
            return None
        best_score = wait_threshold
        best_action: tuple[int, int, str] | None = None
        for r in range(ROWS):
            row_feats = get_features(s, r)
            for c in range(COLS):
                if s.grid[r][c] is not None:
                    continue
                col_norm = c / (COLS - 1)
                feats = row_feats + [col_norm, col_norm * col_norm]
                for idx in available:
                    offset = idx * NUM_FEATURES
                    score = 0
                    for j in range(NUM_FEATURES):
                        score += weights[offset + j] * feats[j]
                    
                    if score > best_score:
                        best_score = score
                        best_action = (r, c, PLANT_NAMES[idx])
        return best_action
    return bot


def get_features(s:PvZSim, row: int) -> list[float]:
    row_zombies = [z for z in s.zombies if z.row == row]
    z_hp = sum(z.hp for z in row_zombies) / 1000
    if row_zombies:
        closest = (1.0 - min(z.x for z in row_zombies) / 10)
    else:
        closest = 0
    shooters = 0
    walls = 0
    has_snow = 0
    for p in s.grid[row]:
        if p is not None:
            if p.kind == "peashooter":
                shooters += 1
            elif p.kind == "snow_pea":
                shooters += 1
                has_snow = 1
            elif p.kind == "repeater":
                shooters += 2
            elif p.kind == "wallnut":
                walls += 1
    total_sunflowers = 0
    for r in range(ROWS):
        for p in s.grid[r]:
            if p is not None and p.kind == "sunflower":
                total_sunflowers += 1
    return [1.0, s.sun / 200.0, z_hp, closest, shooters / 4.0, has_snow, walls / 2.0, total_sunflowers / 10.0]


def mutate(weights: list[float]) -> list[float]:
    new_weights = weights.copy()
    for i in range(len(new_weights)):
        if random.random() < 0.15:
            new_weights[i] += random.gauss(0.0, 0.2)
    return new_weights


def save_genome(filename:str, weights: list[float]):
    with open(filename, "w") as f:
        json.dump(weights, f)


def random_weights() -> list[float]:
    return [random.uniform(-2, 2) for _ in range(WEIGHTS_LEN)]

                                                   
def evaluate(weights:list[float], seeds:list[int]) -> tuple[float, int]:
    total = 0.0
    wins = 0
    bot = make_bot(weights)
    for seed in seeds:
        res = sim.run(bot, seed)
        total += res["kills"] * 100 + min(res["time"], 100)
        if res["won"]:
            total += 2000 + max(0, 500 - res["time"])
            wins += 1
    return total / len(seeds), wins


def evolve(seeds:list[int], pop_size:int = 50, gens: int = 50) -> list[tuple[int, int, str]]:
    pop = [random_weights() for _ in range(pop_size)]
    for gen in range(gens):
        scored = []
        for i, w in enumerate(pop):
            print(i, end=", ", flush=True)
            score, wins = evaluate(w, seeds)
            scored.append((score, wins, w))
        print()
        scored.sort(reverse=True)
        best_score, best_wins, best_w = scored[0]
        print(f"gen {gen}: score:{best_score} wins:{best_wins}")
        save_genome(f"gen{(gen+9)//10*10}.json", best_w)
        top = [item[2] for item in scored[:max(4, pop_size//5)]]
        new_pop = top[:5]

        for _ in range(pop_size // 5):
            new_pop.append(random_weights())

        while len(new_pop) < pop_size:
            p1 = random.choice(top)
            p2 = random.choice(top)
            cut = random.randint(1, len(p1) - 1)
            child = mutate(p1[:cut] + p2[cut:])
            new_pop.append(child)
        pop = new_pop
    return best_w

if __name__ == "__main__":
    train_seeds = list(range(1, 31))
    stage2 = evolve(train_seeds, pop_size=100, gens=100)