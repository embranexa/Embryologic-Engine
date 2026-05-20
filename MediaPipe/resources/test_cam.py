
import cv2

def main():
    # access webcam
    cap = cv2.VideoCapture(0)

    print(cap.get(cv2.CAP_PROP_FRAME_WIDTH),
      cap.get(cv2.CAP_PROP_FRAME_HEIGHT),
      cap.get(cv2.CAP_PROP_FPS))
    
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
   
    while True:
        # pull frame
        ret, frame = cap.read()
        # mirror frame
        frame = cv2.flip(frame, 1)
        # display frame
        cv2.imshow('frame',frame)
        if cv2.waitKey(1) == ord('q'):
            break

    # release everything
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
   main()