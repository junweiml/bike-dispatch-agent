"""规划器：抽象策略、贪心基线与遗传算法。"""

from __future__ import annotations

import math
import random
from abc import ABC, abstractmethod

from app.agent.context import PathSolution, PerceptionSnapshot, Stop
from app.config import (
    GA_CROSSOVER,
    GA_ELITE,
    GA_GENERATIONS,
    GA_MUTATION,
    GA_POPULATION,
)
from app.domain.dispatch import Action
from app.domain.operations import Vehicle

DISTANCE_PENALTY = 0.05


def haversine(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1 = a
    lat2, lng2 = b
    radius = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lng2 - lng1)
    h = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(h))


class Planner(ABC):
    def __init__(self, population_size: int = GA_POPULATION, generations: int = GA_GENERATIONS,
                 random_seed: int | None = None) -> None:
        self.population_size = population_size
        self.generations = generations
        self.random_seed = random_seed
        self.rng = random.Random(random_seed)
        self.last_history: list[tuple[int, float, float]] = []

    @abstractmethod
    def solve(self, snapshot: PerceptionSnapshot, vehicle: Vehicle) -> PathSolution: ...


class GreedyPlanner(Planner):
    """按缺口从大到小依次补齐，同时受载重与仓库库存约束。"""

    def solve(self, snapshot: PerceptionSnapshot, vehicle: Vehicle) -> PathSolution:
        vehicle.current_load = 0
        deficits = sorted(
            ((snapshot.deficit_of(sid), sid) for sid in snapshot.inventories),
            reverse=True,
        )
        surpluses = sorted(
            ((snapshot.surplus_of(sid), sid) for sid in snapshot.inventories),
            reverse=True,
        )
        total_need = sum(qty for qty, _ in deficits)
        load_from_depot = min(total_need, vehicle.capacity, snapshot.depot_stock)
        if load_from_depot > 0:
            vehicle.pickup(load_from_depot)

        stops: list[Stop] = []
        for qty, sid in surpluses:
            if vehicle.free_space <= 0:
                break
            if qty <= 0:
                continue
            take = min(qty, vehicle.free_space)
            if take <= 0:
                continue
            vehicle.pickup(take)
            stops.append(Stop(sid, Action.PICK, take, vehicle.current_load))

        for qty, sid in deficits:
            if vehicle.current_load <= 0:
                break
            if qty <= 0:
                continue
            give = min(qty, vehicle.current_load, snapshot.capacities[sid] - snapshot.inventories[sid])
            if give <= 0:
                continue
            vehicle.drop(give)
            stops.append(Stop(sid, Action.DROP, give, vehicle.current_load))

        objective = sum(stop.quantity for stop in stops)
        return PathSolution(
            stops=stops,
            initial_load=load_from_depot,
            objective=float(objective),
            feasible=True,
            algorithm="GREEDY",
        )


class GeneticPlanner(Planner):
    """遗传算法：染色体 = 站点访问顺序 + 出库装载量。

    解码时按顺序依次装卸，装载量、站点容量与仓库库存共同构成硬约束；
    适应度为“有效搬运量 − 0.05 × 站间里程”，主目标平衡、次目标少跑路。
    """

    def __init__(self, population_size: int = GA_POPULATION, generations: int = GA_GENERATIONS,
                 crossover_rate: float = GA_CROSSOVER, mutation_rate: float = GA_MUTATION,
                 elite_count: int = GA_ELITE, random_seed: int | None = None) -> None:
        super().__init__(population_size, generations, random_seed)
        self.crossover_rate = crossover_rate
        self.mutation_rate = mutation_rate
        self.elite_count = elite_count

    def solve(self, snapshot: PerceptionSnapshot, vehicle: Vehicle) -> PathSolution:
        if self.random_seed is not None:
            self.rng = random.Random(self.random_seed)
        candidates = [
            sid for sid in snapshot.inventories
            if snapshot.deficit_of(sid) > 0 or snapshot.surplus_of(sid) > 0
        ]
        if not candidates:
            self.last_history = []
            return PathSolution(stops=[], initial_load=0, objective=0.0,
                                feasible=True, algorithm="GA")

        max_load = min(vehicle.capacity, snapshot.depot_stock)
        population = [self._random_genome(candidates, max_load)
                      for _ in range(self.population_size)]
        scored = [(self._fitness(genome, snapshot, vehicle), genome) for genome in population]
        history: list[tuple[int, float, float]] = [(0, *self._generation_stats(scored))]

        for generation in range(1, self.generations + 1):
            scored.sort(key=lambda item: item[0], reverse=True)
            children = [genome for _, genome in scored[:self.elite_count]]
            while len(children) < self.population_size:
                parent_a = self._tournament(scored)
                parent_b = self._tournament(scored)
                if self.rng.random() < self.crossover_rate:
                    order_a, order_b = self._order_crossover(parent_a[0], parent_b[0])
                else:
                    order_a, order_b = list(parent_a[0]), list(parent_b[0])
                child_a = (tuple(self._mutate(order_a)), self._mutate_load(parent_a[1], max_load))
                child_b = (tuple(self._mutate(order_b)), self._mutate_load(parent_b[1], max_load))
                children.append(child_a)
                if len(children) < self.population_size:
                    children.append(child_b)
            scored = [(self._fitness(genome, snapshot, vehicle), genome) for genome in children]
            history.append((generation, *self._generation_stats(scored)))

        best = max(scored, key=lambda item: item[0])[1]
        solution = self._decode(best, snapshot, vehicle)
        solution.convergence = self._sample_history(history)
        self.last_history = history
        return solution

    @staticmethod
    def _generation_stats(scored: list[tuple[float, tuple[tuple[str, ...], int]]]) -> tuple[float, float]:
        values = [score for score, _ in scored]
        return max(values), sum(values) / len(values)

    @staticmethod
    def _sample_history(history: list[tuple[int, float, float]], step: int = 10) -> list[dict]:
        """保留每 step 代与最后一行的最优/平均适应度，供运行记录与收敛曲线使用。"""
        picked = [row for row in history if row[0] % step == 0 or row[0] == history[-1][0]]
        return [
            {"gen": int(gen), "best": round(best, 3), "avg": round(avg, 3)}
            for gen, best, avg in picked
        ]

    def _random_genome(self, candidates: list[str], max_load: int) -> tuple[tuple[str, ...], int]:
        order = list(candidates)
        self.rng.shuffle(order)
        return tuple(order), self.rng.randint(0, max_load)

    def _fitness(self, genome: tuple[tuple[str, ...], int],
                 snapshot: PerceptionSnapshot, vehicle: Vehicle) -> float:
        return self._decode(genome, snapshot, vehicle).objective

    def _decode(self, genome: tuple[tuple[str, ...], int],
                snapshot: PerceptionSnapshot, vehicle: Vehicle) -> PathSolution:
        order, load = genome
        vehicle.current_load = 0
        if load > 0:
            vehicle.pickup(load)

        stops: list[Stop] = []
        for station_id in order:
            deficit = snapshot.deficit_of(station_id)
            if deficit > 0:
                free_space = snapshot.capacities[station_id] - snapshot.inventories[station_id]
                give = min(deficit, vehicle.current_load, free_space)
                if give > 0:
                    vehicle.drop(give)
                    stops.append(Stop(station_id, Action.DROP, give, vehicle.current_load))
                continue
            surplus = snapshot.surplus_of(station_id)
            if surplus > 0 and vehicle.free_space > 0:
                take = min(surplus, vehicle.free_space)
                vehicle.pickup(take)
                stops.append(Stop(station_id, Action.PICK, take, vehicle.current_load))

        benefit = sum(stop.quantity for stop in stops)
        objective = benefit - DISTANCE_PENALTY * self._route_distance(stops, snapshot)
        return PathSolution(stops=stops, initial_load=load, objective=objective,
                            feasible=True, algorithm="GA")

    def _route_distance(self, stops: list[Stop], snapshot: PerceptionSnapshot) -> float:
        total = 0.0
        previous: tuple[float, float] | None = None
        for stop in stops:
            point = snapshot.positions.get(stop.station_id)
            if point is None:
                continue
            if previous is not None:
                total += haversine(previous, point)
            previous = point
        return total

    def _order_crossover(self, parent_a: tuple[str, ...],
                         parent_b: tuple[str, ...]) -> tuple[list[str], list[str]]:
        return self._ox(parent_a, parent_b), self._ox(parent_b, parent_a)

    def _ox(self, parent_a: tuple[str, ...], parent_b: tuple[str, ...]) -> list[str]:
        size = len(parent_a)
        if size < 2:
            return list(parent_a)
        left, right = sorted(self.rng.sample(range(size), 2))
        child: list[str | None] = [None] * size
        child[left:right + 1] = parent_a[left:right + 1]
        segment = set(parent_a[left:right + 1])
        fill = [gene for gene in parent_b if gene not in segment]
        index = 0
        for position in range(size):
            if child[position] is None:
                child[position] = fill[index]
                index += 1
        return [gene for gene in child if gene is not None]

    def _mutate(self, order: list[str]) -> list[str]:
        for index in range(len(order)):
            if self.rng.random() < self.mutation_rate:
                other = self.rng.randrange(len(order))
                order[index], order[other] = order[other], order[index]
        return order

    def _mutate_load(self, load: int, max_load: int) -> int:
        if self.rng.random() < self.mutation_rate:
            load += self.rng.choice((-2, -1, 1, 2))
        return max(0, min(max_load, load))

    def _tournament(self, scored: list[tuple[float, tuple[tuple[str, ...], int]]],
                    size: int = 3) -> tuple[tuple[str, ...], int]:
        contenders = self.rng.sample(scored, min(size, len(scored)))
        return max(contenders, key=lambda item: item[0])[1]