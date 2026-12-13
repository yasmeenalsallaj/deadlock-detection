#!/usr/bin/env python3
"""
Deadlock Detection System Simulation
====================================
A comprehensive simulation of deadlock detection using:
1. Resource Allocation Graphs (RAG)
2. Wait-for Graphs with cycle detection
3. Banker's Algorithm for safety checking
4. Deadlock resolution via process termination

Requirements: matplotlib, networkx
Install: pip install matplotlib networkx
"""

import matplotlib.pyplot as plt
import networkx as nx
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional


@dataclass
class Process:
    pid: int
    name: str
    color: str
    held_resources: Dict[int, int] = field(default_factory=dict)
    requested_resources: Dict[int, int] = field(default_factory=dict)

    def __hash__(self):
        return self.pid

    def __eq__(self, other):
        if isinstance(other, Process):
            return self.pid == other.pid
        return False


@dataclass
class Resource:
    rid: int
    name: str
    color: str
    total_instances: int
    available: int

    def __hash__(self):
        return self.rid

    def __eq__(self, other):
        if isinstance(other, Resource):
            return self.rid == other.rid
        return False


class DeadlockDetector:
    """
    Main deadlock detection engine.

    Tracks resource allocations and requests, builds wait-for graphs,
    detects cycles (deadlocks), and can resolve deadlocks by terminating
    processes.
    """

    def __init__(self):
        self.processes: Dict[int, Process] = {}
        self.resources: Dict[int, Resource] = {}
        self.allocation_graph = nx.DiGraph()
        self.wait_for_graph = nx.DiGraph()
        self.history = []

    def add_process(self, pid: int, name: str, color: str = None):
        """Add a process to the system."""
        if color is None:
            color = '#%06x' % (pid * 0x123456 % 0xFFFFFF)
        self.processes[pid] = Process(pid, name, color)
        self.allocation_graph.add_node(f"P{pid}", type='process', color=color)
        self.wait_for_graph.add_node(pid, type='process')

    def add_resource(self, rid: int, name: str, instances: int, color: str = None):
        """Add a resource type with given number of instances."""
        if color is None:
            color = '#%06x' % (rid * 0x654321 % 0xFFFFFF)
        self.resources[rid] = Resource(rid, name, color, instances, instances)
        self.allocation_graph.add_node(f"R{rid}", type='resource', color=color, instances=instances)

    def request_resource(self, pid: int, rid: int, count: int = 1) -> Tuple[bool, str]:
        """
        Request resources. Returns (success, message).
        If resources are unavailable, process blocks and deadlock is checked.
        """
        if pid not in self.processes:
            return False, f"Process {pid} does not exist"
        if rid not in self.resources:
            return False, f"Resource {rid} does not exist"

        process = self.processes[pid]
        resource = self.resources[rid]

        if resource.available >= count:
            # Immediate allocation
            resource.available -= count
            process.held_resources[rid] = process.held_resources.get(rid, 0) + count

            edge_key = (f"R{rid}", f"P{pid}")
            if self.allocation_graph.has_edge(*edge_key):
                self.allocation_graph.edges[edge_key]['weight'] += count
            else:
                self.allocation_graph.add_edge(f"R{rid}", f"P{pid}", weight=count, type='allocation')

            self._record_state(f"Allocated {count} {resource.name} to {process.name}")
            return True, "Allocated"
        else:
            # Process must wait
            process.requested_resources[rid] = process.requested_resources.get(rid, 0) + count

            edge_key = (f"P{pid}", f"R{rid}")
            if self.allocation_graph.has_edge(*edge_key):
                self.allocation_graph.edges[edge_key]['weight'] += count
            else:
                self.allocation_graph.add_edge(f"P{pid}", f"R{rid}", weight=count, type='request')

            self._update_wait_for_graph()
            self._record_state(f"{process.name} waiting for {count} {resource.name}")

            deadlock, cycle = self.detect_deadlock()
            if deadlock:
                return False, f"DEADLOCK DETECTED! Cycle: {' -> '.join(map(str, cycle))}"
            return False, "Waiting (would block)"

    def release_resource(self, pid: int, rid: int, count: int = 1) -> Tuple[bool, str]:
        """Release held resources back to the pool."""
        if pid not in self.processes:
            return False, f"Process {pid} does not exist"
        if rid not in self.resources:
            return False, f"Resource {rid} does not exist"

        process = self.processes[pid]
        resource = self.resources[rid]

        held = process.held_resources.get(rid, 0)
        if held < count:
            return False, f"Process {pid} only holds {held} instances of resource {rid}"

        process.held_resources[rid] -= count
        if process.held_resources[rid] == 0:
            del process.held_resources[rid]
        resource.available += count

        edge_key = (f"R{rid}", f"P{pid}")
        if self.allocation_graph.has_edge(*edge_key):
            current_weight = self.allocation_graph.edges[edge_key]['weight']
            if current_weight <= count:
                self.allocation_graph.remove_edge(*edge_key)
            else:
                self.allocation_graph.edges[edge_key]['weight'] -= count

        self._record_state(f"{process.name} released {count} {resource.name}")
        self._try_grant_waiting()
        self._update_wait_for_graph()

        return True, "Released"

    def terminate_process(self, pid: int):
        """Terminate a process and release all its resources (deadlock recovery)."""
        if pid not in self.processes:
            return False, "Process does not exist"

        process = self.processes[pid]

        # Release all held resources
        held_copy = list(process.held_resources.items())
        for rid, count in held_copy:
            self.release_resource(pid, rid, count)

        # Remove all pending requests
        waiting_copy = list(process.requested_resources.items())
        for rid, count in waiting_copy:
            edge_key = (f"P{pid}", f"R{rid}")
            if self.allocation_graph.has_edge(*edge_key):
                self.allocation_graph.remove_edge(*edge_key)
            del process.requested_resources[rid]

        self._update_wait_for_graph()
        self._record_state(f"TERMINATED {process.name}")
        return True, f"Process {pid} terminated"

    def _try_grant_waiting(self):
        """Attempt to grant pending requests after a resource release."""
        changed = True
        while changed:
            changed = False
            for pid, process in list(self.processes.items()):
                for rid, count in list(process.requested_resources.items()):
                    resource = self.resources[rid]
                    if resource.available >= count:
                        resource.available -= count
                        process.held_resources[rid] = process.held_resources.get(rid, 0) + count
                        del process.requested_resources[rid]

                        req_edge = (f"P{pid}", f"R{rid}")
                        if self.allocation_graph.has_edge(*req_edge):
                            self.allocation_graph.remove_edge(*req_edge)

                        alloc_edge = (f"R{rid}", f"P{pid}")
                        if self.allocation_graph.has_edge(*alloc_edge):
                            self.allocation_graph.edges[alloc_edge]['weight'] += count
                        else:
                            self.allocation_graph.add_edge(f"R{rid}", f"P{pid}", weight=count, type='allocation')

                        self._record_state(f"Granted pending {resource.name} to {process.name}")
                        changed = True

    def _update_wait_for_graph(self):
        """Rebuild wait-for graph from current state."""
        self.wait_for_graph.clear()
        for pid in self.processes:
            self.wait_for_graph.add_node(pid)

        for pid, process in self.processes.items():
            for rid in process.requested_resources:
                for other_pid, other_process in self.processes.items():
                    if rid in other_process.held_resources and other_pid != pid:
                        self.wait_for_graph.add_edge(pid, other_pid)

    def detect_deadlock(self) -> Tuple[bool, List[int]]:
        """
        Detect deadlock by finding cycles in the wait-for graph.
        Returns (is_deadlock, cycle_nodes).
        """
        try:
            cycle = list(nx.find_cycle(self.wait_for_graph, orientation='original'))
            cycle_nodes = [edge[0] for edge in cycle] + [cycle[-1][1]]
            seen = set()
            unique_cycle = []
            for node in cycle_nodes:
                if node not in seen:
                    seen.add(node)
                    unique_cycle.append(node)
            return True, unique_cycle
        except nx.NetworkXNoCycle:
            return False, []

    def detect_deadlock_banker(self) -> Tuple[bool, str]:
        """
        Banker's Algorithm: Check if system is in a safe state.
        Returns (is_unsafe, message).
        """
        work = {rid: r.available for rid, r in self.resources.items()}
        finish = {pid: False for pid in self.processes}

        need = {}
        for pid, process in self.processes.items():
            need[pid] = {}
            for rid, resource in self.resources.items():
                requested = process.requested_resources.get(rid, 0)
                if requested > 0:
                    need[pid][rid] = requested

        safe_sequence = []
        changed = True

        while changed and not all(finish.values()):
            changed = False
            for pid, process in self.processes.items():
                if finish[pid]:
                    continue

                can_satisfy = True
                for rid, count in need.get(pid, {}).items():
                    if work[rid] < count:
                        can_satisfy = False
                        break

                if can_satisfy or pid not in need:
                    for rid, count in process.held_resources.items():
                        work[rid] += count
                    finish[pid] = True
                    safe_sequence.append(pid)
                    changed = True

        if all(finish.values()):
            return False, f"Safe sequence: {' -> '.join(f'P{p}' for p in safe_sequence)}"
        else:
            deadlocked = [pid for pid, done in finish.items() if not done]
            return True, f"Unsafe state! Potentially deadlocked: {[f'P{p}' for p in deadlocked]}"

    def _record_state(self, action: str):
        self.history.append({
            'action': action,
            'processes': {pid: {
                'held': dict(p.held_resources),
                'waiting': dict(p.requested_resources)
            } for pid, p in self.processes.items()},
            'resources': {rid: {
                'available': r.available,
                'total': r.total_instances
            } for rid, r in self.resources.items()}
        })

    def visualize(self, title="Resource Allocation Graph", figsize=(14, 10)):
        """Visualize current system state with RAG and wait-for graph."""
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)

        pos = nx.spring_layout(self.allocation_graph, k=2, iterations=50, seed=42)

        process_nodes = [n for n, attr in self.allocation_graph.nodes(data=True) 
                        if attr.get('type') == 'process']
        resource_nodes = [n for n, attr in self.allocation_graph.nodes(data=True) 
                         if attr.get('type') == 'resource']

        process_colors = [self.allocation_graph.nodes[n]['color'] for n in process_nodes]
        nx.draw_networkx_nodes(self.allocation_graph, pos, nodelist=process_nodes,
                              node_color=process_colors, node_shape='o', 
                              node_size=2000, ax=ax1, edgecolors='black', linewidths=2)

        resource_colors = [self.allocation_graph.nodes[n]['color'] for n in resource_nodes]
        nx.draw_networkx_nodes(self.allocation_graph, pos, nodelist=resource_nodes,
                              node_color=resource_colors, node_shape='s', 
                              node_size=2000, ax=ax1, edgecolors='black', linewidths=2)

        request_edges = [(u, v) for u, v, attr in self.allocation_graph.edges(data=True) 
                        if attr.get('type') == 'request']
        alloc_edges = [(u, v) for u, v, attr in self.allocation_graph.edges(data=True) 
                      if attr.get('type') == 'allocation']

        nx.draw_networkx_edges(self.allocation_graph, pos, edgelist=request_edges,
                              edge_color='red', arrows=True, arrowsize=20, 
                              width=2, style='dashed', ax=ax1, 
                              connectionstyle='arc3,rad=0.1')
        nx.draw_networkx_edges(self.allocation_graph, pos, edgelist=alloc_edges,
                              edge_color='blue', arrows=True, arrowsize=20, 
                              width=2, ax=ax1, connectionstyle='arc3,rad=0.1')

        labels = {}
        for n in process_nodes:
            pid = int(n[1:])
            labels[n] = f"P{pid}\n{self.processes[pid].name}"
        for n in resource_nodes:
            rid = int(n[1:])
            r = self.resources[rid]
            labels[n] = f"R{rid}\n{r.name}\n({r.available}/{r.total_instances})"

        nx.draw_networkx_labels(self.allocation_graph, pos, labels, font_size=9, ax=ax1)

        edge_labels = {(u, v): f"{d['weight']}" for u, v, d in self.allocation_graph.edges(data=True)}
        nx.draw_networkx_edge_labels(self.allocation_graph, pos, edge_labels, 
                                    font_size=8, ax=ax1)

        ax1.set_title("Resource Allocation Graph\n(Red dashed=Request, Blue solid=Allocation)")
        ax1.axis('off')

        if len(self.wait_for_graph.nodes()) > 0:
            pos2 = nx.circular_layout(self.wait_for_graph)
            node_colors = [self.processes[n].color for n in self.wait_for_graph.nodes()]

            nx.draw_networkx_nodes(self.wait_for_graph, pos2, 
                                  node_color=node_colors, node_size=2000, 
                                  ax=ax2, edgecolors='black', linewidths=2)
            nx.draw_networkx_edges(self.wait_for_graph, pos2, 
                                  edge_color='darkred', arrows=True, 
                                  arrowsize=25, width=2.5, ax=ax2)

            labels2 = {n: f"P{n}\n{self.processes[n].name}" for n in self.wait_for_graph.nodes()}
            nx.draw_networkx_labels(self.wait_for_graph, pos2, labels2, 
                                   font_size=10, ax=ax2)

            deadlock, cycle = self.detect_deadlock()
            if deadlock and len(cycle) > 1:
                cycle_edges = list(zip(cycle, cycle[1:] + [cycle[0]]))
                nx.draw_networkx_edges(self.wait_for_graph, pos2, edgelist=cycle_edges,
                                      edge_color='red', arrows=True, arrowsize=30, 
                                      width=4, ax=ax2)
                ax2.set_title(f"Wait-for Graph\nDEADLOCK: {' -> '.join(f'P{c}' for c in cycle)}", 
                             color='red', fontweight='bold')
            else:
                ax2.set_title("Wait-for Graph\n(No deadlock detected)", color='green')
        else:
            ax2.text(0.5, 0.5, "No waiting processes", ha='center', va='center', 
                    transform=ax2.transAxes, fontsize=14)
            ax2.set_title("Wait-for Graph")

        ax2.axis('off')

        plt.suptitle(title, fontsize=16, fontweight='bold')
        plt.tight_layout()
        return fig

    def print_state(self):
        """Print current system state to console."""
        print("=" * 60)
        print("SYSTEM STATE")
        print("=" * 60)

        print("\nProcesses:")
        for pid, p in self.processes.items():
            held = ", ".join([f"R{rid}x{c}" for rid, c in p.held_resources.items()]) or "None"
            waiting = ", ".join([f"R{rid}x{c}" for rid, c in p.requested_resources.items()]) or "None"
            print(f"  P{pid} ({p.name}): Held=[{held}], Waiting=[{waiting}]")

        print("\nResources:")
        for rid, r in self.resources.items():
            print(f"  R{rid} ({r.name}): Available={r.available}/{r.total_instances}")

        deadlock, info = self.detect_deadlock()
        print(f"\nDeadlock Detection: {'DEADLOCK!' if deadlock else 'No deadlock'}")
        if deadlock:
            print(f"  Cycle: {' -> '.join(f'P{c}' for c in info)}")

        safe, msg = self.detect_deadlock_banker()
        print(f"Banker's Check: {msg}")
        print("=" * 60)


# ============================================================
# EXAMPLE USAGE / DEMONSTRATION
# ============================================================

if __name__ == "__main__":
    print("Deadlock Detection System Simulation")
    print("=" * 50)

    # Example 1: Classic 2-process deadlock
    dd = DeadlockDetector()
    dd.add_process(1, "Writer", '#FF6B6B')
    dd.add_process(2, "Reader", '#4ECDC4')
    dd.add_resource(1, "File_A", 1, '#45B7D1')
    dd.add_resource(2, "File_B", 1, '#96CEB4')

    dd.request_resource(1, 1)   # P1 gets File_A
    dd.request_resource(2, 2)   # P2 gets File_B
    dd.request_resource(1, 2)   # P1 waits for File_B
    success, msg = dd.request_resource(2, 1)  # P2 waits for File_A -> DEADLOCK

    print(f"\nDeadlock test result: {msg}")
    dd.print_state()

    fig = dd.visualize("Classic Deadlock Example")
    plt.savefig('deadlock_example.png', dpi=150, bbox_inches='tight')
    print("\nSaved visualization to deadlock_example.png")
    plt.show()
