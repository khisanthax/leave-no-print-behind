"""Laboratory kinematics. No pins or steppers. Only copied into a disposable Klippy."""
from .none import NoneKinematics


class SimKinematics(NoneKinematics):
    def __init__(self, toolhead, config):
        super().__init__(toolhead, config)
        self.toolhead = toolhead
        self.homed = set()

    def set_position(self, newpos, homing_axes):
        self.homed.update(homing_axes)

    def clear_homing_state(self, clear_axes):
        self.homed.difference_update(clear_axes)

    def home(self, homing_state):
        self.toolhead.set_position([0, 0, 0, 0], homing_axes="xyz")

    def get_status(self, eventtime):
        return dict(super().get_status(eventtime), homed_axes="".join(sorted(self.homed)))


def load_kinematics(toolhead, config):
    return SimKinematics(toolhead, config)
