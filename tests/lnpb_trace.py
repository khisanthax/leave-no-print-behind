"""Virtual actuators and command trace for a disposable, pin-free printer."""


class Trace:
    def __init__(self, config):
        printer = config.get_printer()
        self.gcode = printer.lookup_object("gcode")
        self.commands = []
        self.messages = []
        self.gcode.register_output_handler(self.record_output)
        printer.register_event_handler("klippy:ready", self.ready)

    def record_output(self, message):
        if "LNPB" in message or "action:prompt_" in message:
            self.messages.append(message)

    def ready(self):
        for name in ("M104", "M140", "G28", "PROBE", "G1"):
            original = self.gcode.register_command(name, None)
            def record(gcmd, native=original, name=name):
                self.commands.append(gcmd.get_commandline())
                if name in ("G1", "G28"):
                    return native(gcmd)
            self.gcode.register_command(name, record)

    def get_status(self, eventtime):
        return {"commands": list(self.commands), "messages": list(self.messages)}


def load_config(config):
    return Trace(config)
