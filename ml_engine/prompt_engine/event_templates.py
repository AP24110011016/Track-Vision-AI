"""
The ten supported shipment events.

This module is the single source of truth for event codes. The backend
uses it for validation, the database uses it for CHECK constraints and the
prompt builder uses the `visual_scene` text.

`visual_scene` describes ONLY what to draw. It deliberately contains no
tracking IDs, addresses, dates or ETAs: the diffusion model draws pictures,
it never decides shipment facts.
"""

SHIPMENT_EVENTS = [
    {
        "code": "order_confirmed",
        "order": 1,
        "label": "Order confirmed",
        "description": "The order has been received and confirmed by the sender.",
        "visual_scene": "a neatly packed cardboard parcel next to a large friendly check mark on a clipboard",
        "tone_hint": "reassuring",
        "is_problem": False,
    },
    {
        "code": "package_processing",
        "order": 2,
        "label": "Package processing",
        "description": "The parcel is being prepared, labelled and packed at the warehouse.",
        "visual_scene": "a warehouse packing table with a parcel being taped and labelled, shelves in the background",
        "tone_hint": "busy but organised",
        "is_problem": False,
    },
    {
        "code": "picked_up",
        "order": 3,
        "label": "Picked up",
        "description": "A courier has collected the parcel from the sender.",
        "visual_scene": "a courier placing a parcel into the back of a small delivery van",
        "tone_hint": "active",
        "is_problem": False,
    },
    {
        "code": "in_transit",
        "order": 4,
        "label": "In transit",
        "description": "The parcel is travelling between logistics locations.",
        "visual_scene": "a delivery truck driving along a winding road through simple rolling hills",
        "tone_hint": "moving forward",
        "is_problem": False,
    },
    {
        "code": "arrived_at_facility",
        "order": 5,
        "label": "Arrived at sorting facility",
        "description": "The parcel has arrived at a sorting hub.",
        "visual_scene": "parcels moving on a conveyor belt inside a bright sorting facility",
        "tone_hint": "efficient",
        "is_problem": False,
    },
    {
        "code": "customs_clearance",
        "order": 6,
        "label": "Customs clearance",
        "description": "The parcel is being checked by customs for an international shipment.",
        "visual_scene": "a parcel on an inspection desk with a document folder and an official stamp",
        "tone_hint": "careful",
        "is_problem": False,
    },
    {
        "code": "out_for_delivery",
        "order": 7,
        "label": "Out for delivery",
        "description": "The parcel is on the final delivery vehicle.",
        "visual_scene": "a delivery van driving down a calm residential street with houses and trees",
        "tone_hint": "anticipation",
        "is_problem": False,
    },
    {
        "code": "delivery_delayed",
        "order": 8,
        "label": "Delivery delayed",
        "description": "The delivery is running later than planned.",
        "visual_scene": "a parked delivery van under a cloudy sky with a simple clock symbol, calm mood",
        "tone_hint": "honest and calm, not alarming",
        "is_problem": True,
    },
    {
        "code": "delivery_exception",
        "order": 9,
        "label": "Delivery exception",
        "description": "Something needs attention before the delivery can continue.",
        "visual_scene": "a parcel with a small attention sign next to a helpful customer support headset",
        "tone_hint": "supportive, solution-focused",
        "is_problem": True,
    },
    {
        "code": "delivered",
        "order": 10,
        "label": "Successfully delivered",
        "description": "The parcel has been delivered to the recipient.",
        "visual_scene": "a parcel resting on a doorstep in front of a front door with a small potted plant",
        "tone_hint": "warm and satisfied",
        "is_problem": False,
    },
]

EVENTS_BY_CODE = {event["code"]: event for event in SHIPMENT_EVENTS}
EVENT_CODES = tuple(event["code"] for event in SHIPMENT_EVENTS)

# Allowed shipment status transitions (current status -> possible next events).
# Delays and exceptions can happen after pickup; delivered is final.
_AFTER_PICKUP_PROBLEMS = ("delivery_delayed", "delivery_exception")
ALLOWED_TRANSITIONS = {
    None: ("order_confirmed",),
    "order_confirmed": ("package_processing", "delivery_exception"),
    "package_processing": ("picked_up", "delivery_exception"),
    "picked_up": ("in_transit",) + _AFTER_PICKUP_PROBLEMS,
    "in_transit": ("arrived_at_facility", "customs_clearance", "out_for_delivery", "in_transit") + _AFTER_PICKUP_PROBLEMS,
    "arrived_at_facility": ("in_transit", "customs_clearance", "out_for_delivery") + _AFTER_PICKUP_PROBLEMS,
    "customs_clearance": ("in_transit", "arrived_at_facility", "out_for_delivery") + _AFTER_PICKUP_PROBLEMS,
    "out_for_delivery": ("delivered",) + _AFTER_PICKUP_PROBLEMS,
    "delivery_delayed": ("in_transit", "arrived_at_facility", "out_for_delivery", "delivery_exception"),
    "delivery_exception": ("in_transit", "arrived_at_facility", "out_for_delivery", "package_processing",
                           "delivery_delayed"),
    "delivered": (),
}


def is_valid_event(code):
    return code in EVENTS_BY_CODE


def can_transition(current_status, next_event):
    return next_event in ALLOWED_TRANSITIONS.get(current_status, ())
