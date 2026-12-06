import os

import cv2
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

IMG_SIZE = (400, 400)
W_ORB = 0.4
W_HIST = 0.3
W_TEXT = 0.3
ORB_GOOD_FOR_FULL = 50


def load_image(path):
    if not path or not os.path.exists(path):
        return None
    img = cv2.imread(path)
    if img is None:
        return None
    return cv2.resize(img, IMG_SIZE)


def orb_score(img_a, img_b):
    orb = cv2.ORB_create(nfeatures=1000)
    kp_a, des_a = orb.detectAndCompute(cv2.cvtColor(img_a, cv2.COLOR_BGR2GRAY), None)
    kp_b, des_b = orb.detectAndCompute(cv2.cvtColor(img_b, cv2.COLOR_BGR2GRAY), None)
    if des_a is None or des_b is None or len(des_a) < 2 or len(des_b) < 2:
        return 0.0
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
    pairs = matcher.knnMatch(des_a, des_b, k=2)
    good = 0
    for pair in pairs:
        if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance:
            good += 1
    return min(good / ORB_GOOD_FOR_FULL, 1.0)


def hist_score(img_a, img_b):
    def histogram(img):
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hsv], [0, 1], None, [50, 60], [0, 180, 0, 256])
        cv2.normalize(h, h, 0, 1, cv2.NORM_MINMAX)
        return h

    score = cv2.compareHist(histogram(img_a), histogram(img_b), cv2.HISTCMP_CORREL)
    return max(float(score), 0.0)


def text_score(text_a, text_b):
    if not text_a.strip() or not text_b.strip():
        return 0.0
    try:
        vectors = TfidfVectorizer(stop_words="english").fit_transform([text_a, text_b])
    except ValueError:
        return 0.0
    return float(cosine_similarity(vectors[0], vectors[1])[0][0])


def item_text(item):
    return f"{item.title} {item.description or ''}"


def match_score(item_a, item_b, upload_folder):
    txt = text_score(item_text(item_a), item_text(item_b))

    img_a = None
    img_b = None
    if item_a.image_path:
        img_a = load_image(os.path.join(upload_folder, item_a.image_path))
    if item_b.image_path:
        img_b = load_image(os.path.join(upload_folder, item_b.image_path))

    if img_a is not None and img_b is not None:
        orb = orb_score(img_a, img_b)
        hist = hist_score(img_a, img_b)
        total = W_ORB * orb + W_HIST * hist + W_TEXT * txt
        used_images = True
    else:
        orb = 0.0
        hist = 0.0
        total = txt
        used_images = False

    return {
        "total": round(total * 100, 1),
        "orb": round(orb * 100, 1),
        "hist": round(hist * 100, 1),
        "text": round(txt * 100, 1),
        "used_images": used_images,
    }


def find_matches(item, candidates, upload_folder, threshold=25, top=5):
    results = []
    for cand in candidates:
        if cand.category != item.category:
            continue
        scores = match_score(item, cand, upload_folder)
        if scores["total"] >= threshold:
            results.append((cand, scores))
    results.sort(key=lambda r: r[1]["total"], reverse=True)
    return results[:top]