import hid

# Based off of example given in the QMK documentation:
# https://docs.qmk.fm/features/rawhid#simple-example

class RgbRemote:
    def __init__(self, usbVendorId, usbProductId):
        self.usbVendorId = usbVendorId
        self.usbProductId = usbProductId
        self.usage_page = 0xFF60
        self.usage = 0x61
        self.report_length = 32

    def get_interface(self):
        device_interfaces = hid.enumerate(self.usbVendorId, self.usbProductId)
        raw_hid_interfaces = [i for i in device_interfaces if i['usage_page'] == self.usage_page and i['usage'] == self.usage]

        if len(raw_hid_interfaces) > 0:
            interface = hid.Device(path=raw_hid_interfaces[0]['path'])
            #print(f"Manufacturer: {interface.manufacturer}")
            #print(f"Product: {interface.product}")
            self.device = interface

        return self.device

    def send_raw(self, data):
        interface = self.get_interface()

        if interface is None:
            raise RuntimeError(f"Could not find USB HID interface for {self.usbVendorId}:{self.usbProductId}");

        request_data = [0x00] * (self.report_length + 1)
        request_data[0:len(data)] = data
        request_report = bytes(request_data)

        try:
            interface.write(request_report)
            response_report = interface.read(self.report_length, timeout=1000)
        finally:
            interface.close()

        return response_report

    def enable(self):
        response = self.send_raw([0xFE, 0x01])
        return response[1] != 0xFE


    def disable(self):
        response = self.send_raw([0xFE, 0x02])
        return response[1] != 0xFE

    def query(self):
        response = self.send_raw([0xFE, 0x00]);
        if response[1] == 0x01:
            return True
        elif response[1] == 0x02:
            return False
        else:
            raise RuntimeError('Query returned invalid state. Does the firmware support remote RGB?')

    def set_led(self, idx, r, g, b, flags=0):
        response = self.send_raw([
            0xFE,               # Command:    Remote RGB
            0x10,               # SubCommand: Set LEDs
            r, g, b, flags,     # Red, Green, Blue, Flags (Unused)
            0x01,               # Count / Number of LEDs to set
            idx,                # LED id
        ])
        return response[1] != 0xFE

    def set_leds(self, idx, r, g, b, flags=0):
        response = self.send_raw([
            0xFE,               # Command:    Remote RGB
            0x10,               # SubCommand: Set LEDs
            r, g, b, flags,     # Red, Green, Blue, Flags (Unused)
            len(idx),           # Count / Number of LEDs to set
            *idx                # LED ids
        ])
        return response[1] != 0xFE

#controller = RgbRemote(0x32ac, 0x0013)

#controller.enable()
#if not controller.query():
#    print("Could not enable remote RGB mode.")
#    sys.exit(1)
#
#controller.set_led(0, 32, 32, 32)
#controller.set_led(1, 32, 0, 0)
#controller.set_led(2, 0, 32, 0)
#controller.set_led(3, 0, 0, 32)
