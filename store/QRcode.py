# import package
import cv2
import numpy as np
from PIL import Image
from pyzbar.pyzbar import decode
from Face_Recog.camera_stream import open_camera, CAM2_PRODUCT_SHELF, safe_waitkey, safe_destroy_windows

class ProductQrCode():


    def detectID(self):
        cap = open_camera(CAM2_PRODUCT_SHELF)

        cap.set(3,600)
        cap.set(4,480)
        while True:
            ret,img = cap.read()
            if not ret or img is None:
                continue
            code = decode(img)
            for barcode in decode(img):
                myData = barcode.data.decode('utf-8')
                pts = np.array([barcode.polygon],np.int32)
                pts = pts.reshape((-1,1,2))
                cv2.polylines(img,[pts],True,(0,255,0),5)
                pts2 = barcode.rect
                cv2.putText(img,myData,(pts2[0],pts2[1]-10),cv2.FONT_HERSHEY_PLAIN,1,(0,0,255),2)
                
                # print(productIDList)

                # while myData:
                #     return myData
            # cv2.imshow("output", img)
                cap.release()
                safe_destroy_windows()
                return myData
            if safe_waitkey(1) == ord('q'):
                break
        cap.release()
        safe_destroy_windows()