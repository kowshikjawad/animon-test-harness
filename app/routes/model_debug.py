"""Model debug and introspection endpoints.

Lets you probe what the model sees — raw logits, per-class scores,
layer activations, embedding visualisation.
"""

from __future__ import annotations

import base64
import io
import logging

import torch
import torch.nn.functional as F
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from PIL import Image

from app.core.classifier import (
    _load_resnet,
    _load_dinov2,
    FAMILY_IMAGENET_INDICES,
)
from app.core.types import AnimalFamily

logger = logging.getLogger(__name__)
router = APIRouter(tags=["model"])

# ImageNet labels for display
_IMAGENET_LABELS: dict[int, str] = {
    151: "Chihuahua", 152: "Japanese spaniel", 153: "Maltese",
    154: "Pekinese", 155: "Shih-Tzu", 156: "Blenheim spaniel",
    157: "papillon", 158: "toy terrier", 159: "Rhodesian ridgeback",
    160: "Afghan hound", 161: "basset", 162: "beagle", 163: "bloodhound",
    164: "bluetick", 165: "black-and-tan coonhound",
    166: "Walker hound", 167: "English foxhound", 168: "redbone",
    169: "borzoi", 170: "Irish wolfhound", 171: "Italian greyhound",
    172: "whippet", 173: "Ibizan hound", 174: "Norwegian elkhound",
    175: "otterhound", 176: "Saluki", 177: "Scottish deerhound",
    178: "Weimaraner", 179: "Staffordshire bullterrier",
    180: "American Staffordshire terrier", 181: "Bedlington terrier",
    182: "Border terrier", 183: "Kerry blue terrier",
    184: "Irish terrier", 185: "Norfolk terrier", 186: "Norwich terrier",
    187: "Yorkshire terrier", 188: "wire-haired fox terrier",
    189: "Lakeland terrier", 190: "Sealyham terrier", 191: "Airedale",
    192: "cairn", 193: "Australian terrier", 194: "Dandie Dinmont",
    195: "Boston bull", 196: "miniature schnauzer",
    197: "giant schnauzer", 198: "standard schnauzer",
    199: "Scottie", 200: "Tibetan terrier", 201: "silky terrier",
    202: "soft-coated wheaten terrier", 203: "West Highland white terrier",
    204: "Lhasa", 205: "flat-coated retriever",
    206: "curly-coated retriever", 207: "golden retriever",
    208: "Labrador retriever", 209: "Chesapeake Bay retriever",
    210: "German short-haired pointer", 211: "vizsla",
    212: "English setter", 213: "Irish setter", 214: "Gordon setter",
    215: "Brittany spaniel", 216: "clumber", 217: "English springer",
    218: "Welsh springer spaniel", 219: "cocker spaniel",
    220: "Sussex spaniel", 221: "Irish water spaniel",
    222: "kuvasz", 223: "schipperke", 224: "groenendael",
    225: "malinois", 226: "briard", 227: "kelpie",
    228: "komondor", 229: "Old English sheepdog",
    230: "Shetland sheepdog", 231: "collie", 232: "Border collie",
    233: "Bouvier des Flandres", 234: "Rottweiler",
    235: "German shepherd", 236: "Doberman", 237: "miniature pinscher",
    238: "Greater Swiss Mountain dog", 239: "Bernese mountain dog",
    240: "Appenzeller", 241: "EntleBucher", 242: "boxer",
    243: "bull mastiff", 244: "Tibetan mastiff", 245: "French bulldog",
    246: "Great Dane", 247: "Saint Bernard", 248: "Eskimo dog",
    249: "malamute", 250: "Siberian husky", 251: "dalmatian",
    252: "affenpinscher", 253: "basenji", 254: "pug",
    255: "Leonberg", 256: "Newfoundland", 257: "Pyrenean mountain dog",
    266: "standard poodle", 267: "miniature poodle", 268: "toy poodle",
    277: "red fox", 278: "kit fox", 279: "Arctic fox", 280: "grey fox",
    281: "tabby cat", 282: "tiger cat", 283: "Persian cat",
    284: "Siamese cat", 285: "Egyptian cat", 286: "cougar",
    287: "lynx", 288: "leopard", 289: "snow leopard", 290: "jaguar",
    291: "lion", 292: "tiger", 293: "cheetah", 294: "bobcat",
    295: "ocelot", 296: "serval", 297: "caracal",
    300: "stag beetle", 301: "long-horned beetle", 302: "leaf beetle",
    303: "ladybug", 304: "ground beetle", 305: "tiger beetle",
    306: "weevil", 307: "fly", 308: "bee", 309: "ant",
    310: "grasshopper", 311: "cricket", 312: "walking stick",
    313: "cockroach", 314: "mantis", 315: "cicada", 316: "leafhopper",
    317: "lacewing", 318: "dragonfly", 319: "damselfly",
    320: "monarch butterfly", 321: "white butterfly",
    322: "sulphur butterfly", 323: "gossamer-winged butterfly",
    324: "tiger butterfly", 325: "skipper", 326: "admiral",
    327: "ringlet", 328: "satyr", 329: "moth",
    374: "squirrel monkey", 375: "squirrel", 376: "eastern grey squirrel",
    377: "red squirrel", 378: "fox squirrel", 379: "chipmunk",
    380: "rat", 381: "black rat", 382: "brown rat",
    383: "porcupine", 384: "beaver", 385: "guinea pig",
    386: "hamster", 387: "mouse", 388: "shrew", 389: "mole",
}


# ── Schemas ──────────────────────────────────────────────────────────────

class DebugRequest(BaseModel):
    image_base64: str = Field(..., max_length=10_000_000)


class ImageNetClassScore(BaseModel):
    class_id: int
    label: str
    logit: float
    family: str | None = None


class DebugResponse(BaseModel):
    status: str = "success"

    # Top-level classification
    predicted_family: str
    confidence: float
    all_family_scores: dict[str, float]

    # ResNet101 details
    top_10_imagenet: list[ImageNetClassScore]
    total_imagenet_classes_mapped: int  # how many of 1000 classes map to our families

    # DINOv2 details
    embedding_norm: float
    embedding_first_10: list[float]

    # Model info
    resnet101_params: int
    dinov2_params: int
    image_size: tuple[int, int]  # actual size after preprocessing


class ModelInfoResponse(BaseModel):
    resnet101: dict
    dinov2: dict
    families: list[str]
    imagenet_classes_per_family: dict[str, int]


# ── Routes ───────────────────────────────────────────────────────────────

@router.get("/model/info", response_model=ModelInfoResponse)
def model_info():
    """Show what models are loaded and how they're configured."""
    resnet = _load_resnet()
    dinov2 = _load_dinov2()

    return ModelInfoResponse(
        resnet101={
            "params": sum(p.numel() for p in resnet.parameters()),
            "source": "ResNet101 ImageNet pre-trained (cached locally)",
            "output_classes": 1000,
            "family_mapping": "Max-pool of relevant ImageNet class logits",
        },
        dinov2={
            "params": sum(p.numel() for p in dinov2.parameters()),
            "source": "DINOv2 vits14 self-supervised (cached locally)",
            "embedding_dim": 384,
            "used_for": "Visual similarity (cosine) for re-identification",
        },
        families=[f.value for f in AnimalFamily],
        imagenet_classes_per_family={
            f.value: len(FAMILY_IMAGENET_INDICES.get(f, []))
            for f in AnimalFamily
        },
    )


@router.post("/model/debug", response_model=DebugResponse)
def debug_model(body: DebugRequest):
    """Run an image through both models and return raw outputs."""
    # Decode
    try:
        image_bytes = base64.b64decode(body.image_base64)
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image: {e}")

    # Preprocess
    import torchvision.transforms as T
    transform = T.Compose([
        T.Resize(256),
        T.CenterCrop(224),
        T.ToTensor(),
        T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    img_tensor = transform(pil_image).unsqueeze(0)

    # ── ResNet101 ────────────────────────────────────────────────────
    resnet = _load_resnet()
    with torch.no_grad():
        logits = resnet(img_tensor).squeeze(0)  # (1000,)

    # Map to families
    families = list(AnimalFamily)
    family_logits = torch.full((len(families),), -999.0)
    for i, family in enumerate(families):
        indices = FAMILY_IMAGENET_INDICES.get(family, [])
        if indices:
            family_logits[i] = logits[indices].max()

    family_scores = F.softmax(family_logits, dim=0)
    best_idx = family_scores.argmax().item()
    best_family = families[best_idx]
    best_confidence = family_scores[best_idx].item()

    # Top 10 ImageNet classes
    top10_logits, top10_indices = logits.topk(10)
    top10 = []
    for i in range(10):
        cls_id = int(top10_indices[i])
        # Find which family this class maps to
        mapped_family = None
        for fam, indices in FAMILY_IMAGENET_INDICES.items():
            if cls_id in indices:
                mapped_family = fam.value
                break
        top10.append(ImageNetClassScore(
            class_id=cls_id,
            label=_IMAGENET_LABELS.get(cls_id, f"class #{cls_id}"),
            logit=round(float(top10_logits[i]), 2),
            family=mapped_family,
        ))

    # ── DINOv2 ───────────────────────────────────────────────────────
    dinov2 = _load_dinov2()
    with torch.no_grad():
        embedding = dinov2(img_tensor).squeeze(0)  # (384,)

    all_family_scores = {
        f.value: round(float(family_scores[i]), 4)
        for i, f in enumerate(families)
    }

    return DebugResponse(
        predicted_family=best_family.value,
        confidence=round(best_confidence, 4),
        all_family_scores=all_family_scores,
        top_10_imagenet=top10,
        total_imagenet_classes_mapped=sum(
            len(v) for v in FAMILY_IMAGENET_INDICES.values()
        ),
        embedding_norm=round(float(embedding.norm().item()), 4),
        embedding_first_10=[round(float(v), 4) for v in embedding[:10].tolist()],
        resnet101_params=sum(p.numel() for p in resnet.parameters()),
        dinov2_params=sum(p.numel() for p in dinov2.parameters()),
        image_size=(pil_image.width, pil_image.height),
    )