import serial

def main():
    ser = serial.Serial('/dev/ttyUSB0', 115200, timeout=0.05)
    ser.reset_input_buffer()
    ser.reset_output_buffer()
    ser.close()

if __name__ == "__main__":
    print('A*Cleaning Serial Port')

    main()