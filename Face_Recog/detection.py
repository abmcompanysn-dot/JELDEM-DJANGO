import cv2
import os
# import sqlite3
import numpy as np
from PIL import Image
from JELdem.settings import BASE_DIR
from Face_Recog.camera_stream import open_camera, CAM1_ENTRY_EXIT, safe_imshow, safe_waitkey, safe_destroy_windows

detector = cv2.CascadeClassifier(BASE_DIR+'/Face_Recog/haarcascade_frontalface_default.xml')
recognizer = cv2.face.LBPHFaceRecognizer_create()


# # Create a connection witn databse
# conn = sqlite3.connect('db.sqlite3')
# if conn != 0:
#     print("Connection Successful")
# else:
#     print('Connection Failed')
#     exit()

# Creating table if it doesn't already exists
# conn.execute('''create table if not exists facedata ( id int primary key, name char(20) not null)''')

class FaceRecognition:    

    def faceDetect(self, Entry1,):
        face_id = Entry1
        cam = open_camera(CAM1_ENTRY_EXIT)
        

        count = 0

        while(True):

            ret, img = cam.read()
            if not ret or img is None:
                continue
            # img = cv2.flip(img, -1) # flip video image vertically
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(gray, 1.3, 5)

            for (x,y,w,h) in faces:
                startX = x    
                startY = y
                endX = w+x
                endY = h+y
                
                cv2.line(img, (startX, startY), (startX+20, startY), (142,42,27), thickness=2)
                cv2.line(img, (startX, startY), (startX, startY+20), (142,42,27), thickness=2)
                # ending right
                cv2.line(img, (endX, endY), (endX, endY-20), (142,42,27), thickness=2)
                cv2.line(img, (endX, endY), (endX-20, endY), (142,42,27), thickness=2)

                # ending left
                cv2.line(img,(startX+20, endY),(startX, endY), (142,42,27), thickness=2)
                cv2.line(img,(startX, endY-20),(startX, endY), (142,42,27), thickness=2)
                
                # starting left
                cv2.line(img,(endX, startY+20),(endX, startY), (142,42,27), thickness=2)
                cv2.line(img,(endX-20, startY),(endX, startY), (142,42,27), thickness=2)
                
                # cv2.rectangle(img, (x,y), (x+w,y+h), (255,0,0), 2)
                count += 1
                
                # Save the captured image into the datasets folder
                cv2.imwrite(BASE_DIR+'/Face_Recog/dataset/User.' + str(face_id) + '.' + str(count) + ".jpg", gray[y:y+h,x:x+w])

            safe_imshow('Register Face', img)

            k = safe_waitkey(100) # Press 'ESC' for exiting video
            if k == 27:
                break
            elif count >= 30: # Take 30 face sample and stop video
                break
    
    
        cam.release()
        safe_destroy_windows()

    
    def trainFace(self):
        # Path for face image database
        path = BASE_DIR+'/Face_Recog/dataset'

        # function to get the images and label data
        def getImagesAndLabels(path):

            imagePaths = [os.path.join(path,f) for f in os.listdir(path)]     
            faceSamples=[]
            ids = []

            for imagePath in imagePaths:

                PIL_img = Image.open(imagePath).convert('L') # convert it to grayscale
                img_numpy = np.array(PIL_img,'uint8')

                face_id = int(os.path.split(imagePath)[-1].split(".")[1])
                print("face_id",face_id)
                faces = detector.detectMultiScale(img_numpy)

                for (x,y,w,h) in faces:
                    faceSamples.append(img_numpy[y:y+h,x:x+w])
                    ids.append(face_id)

            return faceSamples,ids

        print ("\n Training faces. It will take a few seconds. Wait ...")
        faces,ids = getImagesAndLabels(path)
        recognizer.train(faces, np.array(ids))

        # Save the model into trainer/trainer.yml
        recognizer.save(BASE_DIR+'/Face_Recog/trainer/trainer.yml') # recognizer.save() worked on Mac, but not on Pi

        # Print the numer of faces trained and end program
        print("\n {0} faces trained. Exiting Program".format(len(np.unique(ids))))


    def recognizeFace(self):
        recognizer.read(BASE_DIR+'/Face_Recog/trainer/trainer.yml')
        cascadePath = BASE_DIR+'/Face_Recog/haarcascade_frontalface_default.xml'
        faceCascade = cv2.CascadeClassifier(cascadePath)

        font = cv2.FONT_HERSHEY_SIMPLEX

        confidence = 0
        cam = open_camera(CAM1_ENTRY_EXIT)

        # Define min window size to be recognized as a face
        minW = 0.1*cam.get(3)
        minH = 0.1*cam.get(4)

        while True:

            ret, img =cam.read()
            if not ret or img is None:
                continue

            gray = cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)

            faces = faceCascade.detectMultiScale(
                gray,
                scaleFactor = 1.2,
                minNeighbors = 5,
                minSize = (int(minW), int(minH)),
            )

            for(x,y,w,h) in faces:
                startX = x    
                startY = y
                endX = w+x
                endY = h+y
                
                cv2.line(img, (startX, startY), (startX+20, startY), (142,42,27), thickness=2)
                cv2.line(img, (startX, startY), (startX, startY+20), (142,42,27), thickness=2)
                # ending right
                cv2.line(img, (endX, endY), (endX, endY-20), (142,42,27), thickness=2)
                cv2.line(img, (endX, endY), (endX-20, endY), (142,42,27), thickness=2)

                # ending left
                cv2.line(img,(startX+20, endY),(startX, endY), (142,42,27), thickness=2)
                cv2.line(img,(startX, endY-20),(startX, endY), (142,42,27), thickness=2)
                
                # starting left
                cv2.line(img,(endX, startY+20),(endX, startY), (142,42,27), thickness=2)
                cv2.line(img,(endX-20, startY),(endX, startY), (142,42,27), thickness=2)
                
                face_id, confidence = recognizer.predict(gray[y:y+h,x:x+w])

                # Check if confidence is less then 100 ==> "0" is perfect match 
                if (confidence < 100):
                    name = 'Detecting...'
                else:
                    name = "Unknown"
                
                cv2.putText(img, str(name), (10,5), font, 1, (255,255,255), 2)
                # cv2.putText(img, str(confidence), (x+5,y+h-5), font, 1, (255,255,0), 1)

            safe_imshow('Detect Face', img)

            k = safe_waitkey(10) # Press 'ESC' for exiting video
            if k == 27:
                break
            if confidence > 50:
                break

        print("\n Exiting Program")
        cam.release()
        safe_destroy_windows()
        print(face_id)
        return face_id