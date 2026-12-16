"""Offline food candidates. The user must check the result before recipe search."""
from functools import lru_cache
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
from threading import Lock

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / "models"
FILES = {
    "food-clip.onnx": "0898a3facfdb27f0a041e57649b4989cfd094e4a0040d6ae75ed69917dfc7328",
    "tokenizer.json": "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
}
FOODS = {
    "eggs":"鸡蛋", "tomatoes":"番茄", "carrots":"胡萝卜", "broccoli":"西兰花",
    "cauliflower":"花菜", "bok choy":"青菜", "spinach":"菠菜", "cabbage":"卷心菜",
    "napa cabbage":"白菜", "scallions":"葱", "garlic":"蒜", "ginger roots":"姜",
    "potatoes":"土豆", "onions":"洋葱", "mushrooms":"蘑菇", "cucumbers":"黄瓜",
    "eggplants":"茄子", "bell peppers":"甜椒", "pumpkin":"南瓜", "sweet potatoes":"红薯",
    "celery":"芹菜", "corn on the cob":"玉米", "green beans":"四季豆", "peas":"豌豆",
    "tofu":"豆腐", "raw fish":"鱼", "shrimp":"虾", "raw chicken":"鸡肉",
    "pork":"猪肉", "beef":"牛肉", "milk cartons":"牛奶", "a bowl of rice":"米饭",
    "noodles":"面条", "bread":"面包", "apples":"苹果", "oranges":"橙子", "bananas":"香蕉",
    "strawberries":"草莓", "grapes":"葡萄", "lemons":"柠檬", "watermelon":"西瓜",
    "an empty fridge":"", "a kitchen":"", "plastic bags and bottles":"", "an unrelated object":"",
    "a person":"", "a document":"", "a cooked mixed dish":"", "a blurry photo":"",
}
lock = Lock()


def available():
    return all((ROOT / name).is_file() for name in FILES) and all(
        find_spec(mod) is not None for mod in ("onnxruntime", "tokenizers"))


@lru_cache(maxsize=1)
def model():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    for name, digest in FILES.items():
        with (ROOT / name).open("rb") as file:
            checksum = sha256()
            for chunk in iter(lambda: file.read(1048576), b""):
                checksum.update(chunk)
            if checksum.hexdigest() != digest:
                raise ValueError("model checksum")
    tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tokenizer.enable_padding(pad_id=49407)
    tokens = tokenizer.encode_batch(["a photo of " + food for food in FOODS])
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    session = ort.InferenceSession(str(ROOT / "food-clip.onnx"), options, providers=["CPUExecutionProvider"])
    return session, np.array([t.ids for t in tokens], dtype=np.int64), np.array(
        [t.attention_mask for t in tokens], dtype=np.int64)


def identify(image):
    with lock:
        session, ids, mask = model()
        w, h = image.size
        crops = [image] + [image.crop((int(w*x), int(h*y), int(w*(x+.6)), int(h*(y+.6))))
                           for x in (0, .4) for y in (0, .4)]
        pixels = np.stack([np.asarray(im.resize((224, 224), Image.Resampling.BICUBIC)) for im in crops])
        pixels = (pixels / 255.0 - [.48145466, .4578275, .40821073]) / [.26862954, .26130258, .27577711]
        logits, = session.run(["logits_per_image"], {"input_ids": ids, "attention_mask": mask,
                            "pixel_values": pixels.transpose(0, 3, 1, 2).astype(np.float32)})
        scores = np.exp(logits - logits.max(axis=1, keepdims=True))
        scores /= scores.sum(axis=1, keepdims=True)
        names = list(FOODS.values())
        candidates = {}
        for row in scores:
            best = int(row.argmax())
            if names[best] and row[best] >= .32:
                candidates[names[best]] = max(row[best], candidates.get(names[best], 0))
        return "、".join(sorted(candidates, key=candidates.get, reverse=True))
