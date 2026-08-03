from django.shortcuts import render, redirect
from Face_Recog.detection import FaceRecognition
from Face_Recog.enterFace import EnterFaceRecognition
from Face_Recog.exitFace import ExitFaceRecognition
from django.core.exceptions import ObjectDoesNotExist
from Face_Recog.models import UserProfile
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .QRcode import ProductQrCode
from django.views import View
from .models import Product
from .models import Order
from .models import Visit
from gtts import gTTS
import os
from datetime import datetime
import playsound


faceRecognition = FaceRecognition()
enterfaceRecognition = EnterFaceRecognition()
exitfaceRecognition = ExitFaceRecognition()
productQrCode = ProductQrCode()
beepfileAudioPath = "Face_Recog/static/audio/beep.mp3"

# audio function
def audioSpeaker(audioSpeaker):
    speechAudio = audioSpeaker
    language = 'en'
    dateString = datetime.now().strftime("%d%m%Y%H%M%S")
    output = gTTS(text=speechAudio, lang=language, slow=False)
    fileAudioPath = "Face_Recog/static/audio/output"+dateString+".mp3"
    output.save(fileAudioPath)
    playsound.playsound(fileAudioPath, True)
    os.remove(fileAudioPath)

# generate the invoice
# have to work on it afterwards

# user check in the store
def checkIn(request):
    try:
        face_id = enterfaceRecognition.enterFace()
        request.session['enterCustomerID'] = int(face_id)
        # Visit is the server-side source of truth for "who is currently in
        # the store" -- the product-detection CV service (Phase 5) has no
        # browser session of its own, so it looks the active shopper up here.
        Visit.start(int(face_id))
        # audio beep
        playsound.playsound(beepfileAudioPath, True)
        playAudioCheckInUser = "Welcome To JELdem cashierless Store"
        audioSpeaker(playAudioCheckInUser)
        return redirect('welcome', str(face_id))
    except Exception as e:
        pass

def userWelcomePage(request):
    try:
        return render(request, 'store/userWelcomePage.html')
    except Exception as e:
        print("Error - userWelcomePage ", e)
        return render(request, 'store/userWelcomePage.html')


def welcome(request, face_id):
    try:
        data = {
            'user': UserProfile.objects.get(face_id=face_id)
        }
        return redirect('storeIndex')
    except ObjectDoesNotExist:
        return redirect('storeIndex')


def storeIndex(request):
    try:
        enterCustomerID = request.session.get('enterCustomerID')
        customers = UserProfile.getUserByID(enterCustomerID)
        print("[INFO] customer audio : ", str(customers))
        totalCustomers = UserProfile.getAllUsers()
        allProducts = Product.get_all_products()
        return render(request, 'store/storeIndex.html', {'customers': customers, 'totalCustomers': totalCustomers, 'allProducts': allProducts})
    except Exception as e:
        print("Error - storeIndex = ", e)
        return render(request, 'store/storeIndex.html')


def productInfo(request):
    try:
        productID = productQrCode.detectID()
        # audio beep
        playsound.playsound(beepfileAudioPath, True)
        # speak the event
        productPickUpEvent = "Sir, you have picked the product"
        audioSpeaker(productPickUpEvent)

        visit = Visit.get_active_visit()
        if visit:
            visit.add_product(productID)
            print("[INFO] Visit", visit.id, "cart =", visit.cart_json)
        return redirect('storeIndex')
    except Exception as e:
        print("Error - productInfo = ", e)
        return redirect('storeIndex')


@csrf_exempt
@require_POST
def add_to_cart_api(request):
    """
    Called by the product-detection CV service (Phase 5) instead of a human
    doing a manual barcode scan. No browser session exists for that caller,
    so the current shopper is looked up via the active Visit instead.
    """
    import json
    try:
        payload = json.loads(request.body)
        product_id = payload['product_id']
    except (ValueError, KeyError):
        return JsonResponse({'error': 'expected JSON body with product_id'}, status=400)

    visit = Visit.get_active_visit()
    if not visit:
        return JsonResponse({'error': 'no active visit'}, status=404)

    visit.add_product(product_id)
    return JsonResponse({'ok': True, 'visit_id': visit.id, 'cart': visit.cart_json})


class Cart(View):
    try:
        def get(self, request):
            visit = Visit.get_active_visit()
            cart = visit.cart_json if visit else {}
            products = Product.getProductsById(list(cart.keys()))
            return render(request, 'store/cart.html', {'products': products})
    except Exception as e:
        print("Error - cart = ", e)


class CheckOut(View):
    try:
        def get(self, request):
            # recognised face on exit Gate
            face_id = exitfaceRecognition.exitFace()
            faceID = int(face_id)
            # create a session for exit customer ID
            request.session['exitCustomerID'] = faceID
            enterCustomerID = request.session.get('enterCustomerID')
            exitCustomerID = request.session.get('exitCustomerID')
            # checking the enterance and exit IDs
            if (enterCustomerID == exitCustomerID):
                visit = Visit.get_active_visit()
                cart = visit.cart_json if visit else {}
                print("[INFO ]cart = ", cart)
                products = Product.getProductsById(list(cart.keys()))
                print("[INFO ]customerid = ", exitCustomerID,
                      " cart = ", cart, " products = ", products)

                for product in products:
                    order = Order(product=product,
                                  customer=UserProfile(
                                  face_id=exitCustomerID),
                                  price=product.price,
                                  quantity=cart.get(str(product.idProduct)))

                    order.save()
                    # audio beep
                    playsound.playsound(beepfileAudioPath, True)
                    exitSoundPlay = "Thank you shopping with JELdem. Visit Again. Have a Great Day ahead."
                    audioSpeaker(exitSoundPlay)
                    playsound.playsound(beepfileAudioPath, True)
                if visit:
                    visit.close()
                request.session.clear()
                return redirect('dashboard', exitCustomerID)
    except Exception as e:
        print("Error - checkout = ", e)