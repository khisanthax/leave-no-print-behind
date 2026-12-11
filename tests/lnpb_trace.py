"""Virtual actuators and command trace for a disposable, pin-free printer."""


class Trace:
    def __init__(self, config):
        printer = config.get_printer()
        self.gcode = printer.lookup_object("gcode")
        self.commands = []
        printer.register_event_handler("klippy:ready", self.ready)

    def ready(self):
        for name in ("M104", "M140", "G28", "PROBE", "G1"):
            original = self.gcode.register_command(name, None)
            def record(gcmd, native=original, name=name):
                self.commands.append(gcmd.get_commandline())
                if name in ("G1", "G28"):
                    return native(gcmd)
            self.gcode.register_command(name, record)

    def get_status(self, eventtime):
        return {"commands": list(self.commands)}


def load_config(config):
    return Trace(config)
