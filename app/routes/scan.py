"""Scan endpoint — the core re-identification loop.

POST /api/v1/scan
    Accepts a cropped image, classifies the animal family using ResNet101,
    extracts a visual embedding, checks familiarity against global scan
    history (spatiotemporal + visual similarity), and returns all extracted
    info.

GET /api/v1/scan/history/count
    Returns the total number of scans recorded.
"""

from __future__ import annotations

import base64
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.classifier import classify_image
from app.core.familiarity import (
    ScanTuple,
    check_familiarity,
    embedding_similarity,
    familiarity_message,
)
from app.core.scan_history_store import add_scan, count_recent_scans, get_scan_history
from app.core.types import AnimalFamily, FamiliarityTier
from app.models.database import get_db
from app.schemas.animon import FamilyScore, ScanRequest, ScanResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["scan"])


class ScanCountResponse(BaseModel):
    count: int


# ── ImageNet label lookup (for debug display) ─────────────────────────────
# A small subset of ImageNet labels that might appear for animals.
_IMAGENET_LABELS: dict[int, str] = {
    7: "cock", 8: "hen", 9: "ostrich", 10: "brambling", 11: "goldfinch",
    12: "house finch", 13: "junco", 14: "indigo bunting", 15: "robin",
    16: "bulbul", 17: "jay", 18: "magpie", 19: "chickadee", 20: "water ouzel",
    21: "kite", 22: "bald eagle", 23: "vulture", 24: "great grey owl",
    72: "black widow spider", 73: "tarantula", 74: "harvestman", 75: "scorpion",
    76: "garden spider", 77: "tick",
    80: "black grouse", 81: "ptarmigan", 82: "ruffed grouse", 83: "prairie chicken",
    84: "peacock", 85: "quail", 86: "partridge", 87: "grey parrot", 88: "macaw",
    89: "sulphur-crested cockatoo", 90: "lorikeet",
    127: "white stork", 128: "black stork", 129: "spoonbill", 130: "flamingo",
    131: "little blue heron", 132: "American egret", 133: "bittern",
    134: "crane", 135: "limpkin", 136: "European gallinule",
    137: "American coot", 138: "bustard", 139: "ruddy turnstone",
    140: "red-backed sandpiper", 141: "redshank", 142: "dowitcher",
    143: "oystercatcher", 144: "pelican", 145: "king penguin",
    146: "albatross", 147: "grey whale", 148: "killer whale",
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
    258: "Sussex spaniel", 259: "Tibetan terrier", 260: "Australian cattle dog",
    261: "Old English sheepdog", 262: "Border terrier",
    263: "German shepherd", 264: "Doberman", 265: "boxer",
    266: "standard poodle", 267: "miniature poodle", 268: "toy poodle",
    277: "red fox", 278: "kit fox", 279: "Arctic fox",
    280: "grey fox", 281: "tabby cat", 282: "tiger cat",
    283: "Persian cat", 284: "Siamese cat", 285: "Egyptian cat",
    286: "cougar", 287: "lynx", 288: "leopard", 289: "snow leopard",
    290: "jaguar", 291: "lion", 292: "tiger", 293: "cheetah",
    294: "bobcat", 295: "ocelot", 296: "serval", 297: "caracal",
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
    397: "rabbit", 398: "hare", 399: "Angora rabbit",
    400: "opossum", 401: "kangaroo", 402: "wallaby",
    403: "koala", 404: "wombat", 405: "badger",
}


@router.get("/scan/history/count", response_model=ScanCountResponse)
def scan_count(db: Session = Depends(get_db)):
    """Return the total number of scans currently in the database."""
    return ScanCountResponse(count=count_recent_scans(db))


@router.post("/scan", response_model=ScanResponse)
def scan(body: ScanRequest, db: Session = Depends(get_db)):
    """Process a scan: classify, extract embedding, check familiarity."""
    # ── Decode image ────────────────────────────────────────────────────
    try:
        image_bytes = base64.b64decode(body.image_base64)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid base64: {e}")

    # ── Classify ────────────────────────────────────────────────────────
    try:
        result = classify_image(image_bytes)
    except RuntimeError as e:
        logger.error("Classification failed: %s", e)
        raise HTTPException(status_code=503, detail=f"Classifier unavailable: {e}")

    if result.status == "uncertain":
        return ScanResponse(
            status="uncertain",
            message=f"Low confidence ({result.confidence:.1%}) — try a clearer photo.",
            confidence=result.confidence,
        )

    # ── Load scan history for familiarity check ─────────────────────────
    history = list(get_scan_history(db, family=result.family))

    now = datetime.now(timezone.utc)
    current = ScanTuple(
        family=result.family,
        latitude=body.latitude or 0.0,
        longitude=body.longitude or 0.0,
        timestamp=now,
        embedding=result.embedding,
    )

    familiarity = check_familiarity(current, history, now=now)

    # ── Best-match embedding similarity ─────────────────────────────────
    best_similarity = None
    best_id = None
    if familiarity.matched_tuple and familiarity.matched_tuple.embedding and result.embedding:
        best_similarity = round(
            embedding_similarity(result.embedding, familiarity.matched_tuple.embedding),
            4,
        )

    # ── Record this scan ────────────────────────────────────────────────
    add_scan(
        db,
        family=result.family,
        latitude=body.latitude or 0.0,
        longitude=body.longitude or 0.0,
        embedding=result.embedding,
        scanned_at=now,
    )
    db.commit()

    # ── Build message ──────────────────────────────────────────────────
    if familiarity.tier == FamiliarityTier.NEW:
        msg = f"Identified: {result.family.value.title()} ({result.confidence:.0%} confidence)"
    elif familiarity.tier == FamiliarityTier.PROBABLY_FAMILIAR:
        msg = f"Probably the same {result.family.value.title()} — familiar location and appearance."
    else:
        if best_similarity and best_similarity > 0.9:
            msg = f"Confirmed revisit — same {result.family.value.title()}! Visual match: {best_similarity:.0%}"
        else:
            msg = f"Definitely a returning {result.family.value.title()} — same location as before."

    # ── Build family scores list ────────────────────────────────────────
    all_scores = [
        FamilyScore(family=AnimalFamily(f), score=s)
        for f, s in (result.all_scores or {}).items()
    ]
    all_scores.sort(key=lambda x: x.score, reverse=True)

    # ── ImageNet label ─────────────────────────────────────────────────
    top_label = _IMAGENET_LABELS.get(result.top_imagenet_class, f"class #{result.top_imagenet_class}")

    return ScanResponse(
        status=result.status,
        message=msg,
        animal_family=result.family,
        confidence=result.confidence,
        all_scores=all_scores,
        top_imagenet_class=result.top_imagenet_class,
        top_imagenet_label=top_label,
        top_imagenet_score=result.top_imagenet_score,
        familiarity_tier=familiarity.tier,
        familiarity_score=familiarity.score,
        best_match_similarity=best_similarity,
        best_match_id=str(familiarity.matched_tuple) if familiarity.matched_tuple else None,
        scans_checked=len(history),
    )