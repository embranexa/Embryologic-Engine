other ppl:
- https://github.com/torinmb/mediapipe-touchdesigner/issues/112
- https://www.claudiuscoenen.de/2024/09/touchdesigner-on-linux-using-bottles-and-wine/
- https://derivative.ca/community-post/experimental-setup-touchdesigner-linux-bottles/72962

Debugging Steps:

[CAMERA]

1. Verify Webcam Resolution and Compatibility
MediaPipe requires a 720p input resolution. Check if your webcam supports 720p natively.
Run a simple test outside of TouchDesigner to confirm the webcam resolution:
v4l2-ctl --list-formats-ext
This command lists supported resolutions and formats for your webcam. Ensure 720p is available.
If your webcam does not support 720p, you can use ffmpegor v4l2loopbackto scale the resolution to 720p before feeding it into TouchDesigner.

2. Resolution Mismatch
If the webcam feed is distorted, it could be due to a resolution mismatch. Try forcing the resolution to 720p:
Modify the plugin's code (if possible) to explicitly set the resolution to 720p.
Alternatively, use a virtual webcam tool like v4l2loopback to preprocess the webcam feed:
sudo modprobe v4l2loopback
ffmpeg -f v4l2 -i /dev/video0 -vf scale=1280:720 -f v4l2 /dev/video1
This creates a virtual webcam (/dev/video1) with a 720p feed.

3. Color Space and Rendering Issues
RGB artifacts and green screens often indicate color space mismatches. MediaPipe might expect a specific format (e.g., YUV or RGB).
Check if the plugin allows you to specify the color space or format. If not, preprocess the webcam feed using ffmpeg:
ffmpeg -f v4l2 -i /dev/video0 -pix_fmt rgb24 -f v4l2 /dev/video1

[PLUGIN]

4. Plugin Code Debugging
If you're comfortable with Python, you can debug the plugin's code. Look for the part where the webcam feed is processed and rendered in Chromium.
Add logging statements to inspect the resolution, color space, and other parameters being passed to MediaPipe.
- MediaPipe.tox

5. Chromium Debugging
Since the plugin launches a Chromium browser to host MediaPipe tasks, you can debug the browser directly:
Open the Chromium browser manually within Bottles and test the webcam feed.
Check for any error messages or logs in the Chromium console (press Ctrl+Shift+I to open Developer Tools).

[BOTTLES]

6. Check Bottles Configuration
Bottles emulates a Windows environment, but there might be issues with how Chromium interacts with Wine. Ensure the following:
Install the latest version of Bottles and Wine.
Use a Bottles environment configured for multimedia applications (e.g., DXVK for DirectX compatibility).
Install dependencies like v4l2 and libjpeg in the Bottles environment.

[FALLBACK]

7. Fallback: Run MediaPipe Separately
If the plugin continues to cause issues, consider running MediaPipe tasks separately and feeding the output into TouchDesigner:
Use Python to run MediaPipe models directly (e.g., hand tracking, pose estimation).
Stream the processed data (e.g., landmarks) to TouchDesigner via OSC or WebSocket.
- https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer

=====

TouchDesigner integrates the Chromium Embedded Framework (CEF) to allow developers to render web pages and web-based content directly within their projects. This functionality is primarily utilized through the Web Render TOP and the webBrowser palette component. 
