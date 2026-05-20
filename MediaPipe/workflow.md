[Virtual_Cam]
- [close] sudo modprobe -r v4l2loopback
- [start] sudo modprobe v4l2loopback
    - devices=2
- [start_enhanced] sudo modprobe v4l2loopback devices=1 video_nr=1 card_label="VirtualCam" exclusive_caps=1
- USB cam -> /dev/video0 + /dev/video1
    -> [PW] "USB CAMERA (V4L2)"."capture_1"[blue]
- modprobe -> /dev/video2
    -> [PW] "Dummy video device (0x0000)"."capture_1"[blue]
- [list] ls /dev/video*
- [metadata] v4l2-ctl --device=/dev/video2 --all
- [gstreamer] gst-launch-1.0 v4l2src device=/dev/video2 ! autovideosink
    -> [PW] nothing

[MP]
- wget -q https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task

[TD]
- virtual cam = "Dummy video device (0x0001) | V1|||1|||1|||0|||Dummy video device (0x0001)"
- only registers when python app is actively streaming video into it
- problem: (virtual cam -> Video Device In TOP) x (close python app) -> TD crashes
    - solution: switch Video Device.device back to USB camera
    -> problem: TD locks onto USB cam, preventing python app
- blue

[webcam]

- "[video4linux2,v4l2 @ 0x65477fe5aec0] ioctl(VIDIOC_DQBUF): Invalid argument"
[log_USB_activity] sudo dmesg -w
- "usb usb1-port3: Cannot enable. Maybe the USB cable is bad?"
[reset_drivers] ./reset_drivers.sh
