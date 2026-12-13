# Deadlock Detection System Simulation

A Python project for simulating deadlocks in operating systems. It demonstrates how processes request and use shared resources, how deadlocks are detected using graph-based techniques, and how the system can recover from them.

# Project Overview

The project simulates processes competing for system resources. It keeps track of allocated and requested resources, checks for circular dependencies between processes, and identifies deadlocks when they occur.

It also includes a safety check and a process termination method to demonstrate deadlock recovery.

# Features

- **Resource Allocation Graph (RAG):** Shows processes, resources, and the connections between resource requests and allocations.
- **Wait-For Graph (WFG):** Shows which processes are waiting for resources held by other processes.
- **Deadlock Detection:** Uses cycle detection in the Wait-For Graph to identify deadlocks.
- **Banker's Algorithm:** Checks whether the current system state is safe or unsafe.
- **Deadlock Recovery:** Allows a process to be terminated and its allocated resources to be released.
- **Graph Visualization:** Generates visual representations of the Resource Allocation Graph and Wait-For Graph.
- **System State Monitoring:** Displays process information, allocated resources, pending requests, and resource availability.

# Technologies Used

- Python 3
- NetworkX
- Matplotlib
- Dataclasses
- Object-Oriented Programming (OOP)



# Project Structure

```text
Deadlock-Detection-System/
│
├── deadlock_detection_system.py
└── README.md
```

# Academic Information

**Course:** Operating Systems

**Project:** Deadlock Detection System Simulation



---

Operating Systems course project focused on deadlock detection, resource allocation, and recovery using Python.
