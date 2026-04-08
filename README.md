# Sophia Hexapod - Bringup

This workspace contains the packages to control and simulate the **Sophia Hexapod** robot with ROS 2.

## Launching Sophia Teleop

To launch the full system (Brain, Teleop, Simulator, and RViz):

```bash
ros2 launch sophia_bringup sophia_teleop.launch.py
```

### Launch Arguments

You can customize the execution using the `arg:=value` notation:

- `sim:=false`: Disable the **Genesis** physics simulator.
- `rviz:=false`: Disable the **RViz2** visualization.
- `mode:=real`: Choose between `skeleton` (default) or `real` robot models.

Example for minimal execution (no sim, no rviz):
```bash
ros2 launch sophia_bringup sophia_teleop.launch.py sim:=false rviz:=false
```

---
*Created by Antigravity*
