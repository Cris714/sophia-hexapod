import numpy as np

# ---------------------------------------------------------------------------
# Constants (from config.h)
# ---------------------------------------------------------------------------

sin = np.sin
cos = np.cos

T = lambda x, y, z, theta, phi, psi: np.array([
    [cos(phi)*cos(psi), -cos(phi)*sin(psi), sin(phi), x],
    [sin(theta)*sin(phi)*cos(psi)+cos(theta)*sin(psi), -sin(theta)*sin(phi)*sin(psi)+cos(theta)*cos(psi), -sin(theta)*cos(phi), y],
    [-cos(theta)*sin(phi)*cos(psi)+sin(theta)*sin(psi), cos(theta)*sin(phi)*sin(psi)+sin(theta)*cos(psi), cos(theta)*cos(phi), z],
    [0., 0., 0., 1.]
], dtype=float)

class InverseKinematics:
    def __init__(self, hip_length, femur_length, tibia_length):
        # Convert to cm
        self.hip_length = hip_length * 100
        self.femur_length = femur_length * 100
        self.tibia_length = tibia_length * 100

    def leg_ik(self, x, y, z):
        """
        x: radial outward
        y: vertical (negative = down)
        z: lateral
        """
        dr     = np.sqrt(x*x + z*z) - x
        xfemur = x - self.hip_length
        r      = np.sqrt((xfemur + dr)**2 + y*y)
        r2     = r * r
        x_intersect = (r2 - self.tibia_length**2) / (2*self.femur_length) + self.femur_length / 2.0

        theta0 = np.arctan2(z, x)
        theta1 = np.arctan2(y, xfemur + dr) + np.arccos(
            np.clip(x_intersect / np.sqrt(r2), -1.0, 1.0)
        )
        theta2 = -np.arccos(
            np.clip((x_intersect - self.femur_length) / self.tibia_length, -1.0, 1.0)
        )

        return float(theta0), float(theta1), float(theta2)
