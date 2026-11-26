/**
 * The ten fixed shipment stages for pages that cannot call the authenticated
 * /api/events endpoint (landing page, public tracking page).
 * Codes and order match ml_engine/prompt_engine/event_templates.py exactly.
 */
export const STAGES = [
    { code: "order_confirmed", order: 1, label: "Order Confirmed", is_problem: false,
      customer: "We have your order and it is confirmed." },
    { code: "package_processing", order: 2, label: "Package Processing", is_problem: false,
      customer: "Your parcel is being packed and labelled." },
    { code: "picked_up", order: 3, label: "Picked Up", is_problem: false,
      customer: "A courier has collected your parcel." },
    { code: "in_transit", order: 4, label: "In Transit", is_problem: false,
      customer: "Your parcel is on the move between our locations." },
    { code: "arrived_at_facility", order: 5, label: "Arrived at Sorting Facility", is_problem: false,
      customer: "Your parcel reached a sorting hub." },
    { code: "customs_clearance", order: 6, label: "Customs Clearance", is_problem: false,
      customer: "Customs is checking your international parcel." },
    { code: "out_for_delivery", order: 7, label: "Out for Delivery", is_problem: false,
      customer: "Your parcel is on the final delivery vehicle." },
    { code: "delivery_delayed", order: 8, label: "Delivery Delayed", is_problem: true,
      customer: "Your delivery is running late. We will keep this page updated." },
    { code: "delivery_exception", order: 9, label: "Delivery Exception", is_problem: true,
      customer: "Something needs attention before delivery can continue." },
    { code: "delivered", order: 10, label: "Successfully Delivered", is_problem: false,
      customer: "The shipment record says your parcel was delivered." },
];

/** Fictional sample palettes (copied from the dataset brand.json files) for landing-page demos. */
export const SAMPLE_PALETTES = {
    theme: { name: "TrackVision", primary: "#657E6C", secondary: "#B3C4B4", accent: "#E5DDF0" },
    evergreen: { name: "Evergreen Express", primary: "#2F5D46", secondary: "#F2EBDD", accent: "#C8893E",
        words: "colour palette of dark green, white and orange", style: "flat vector illustration, rounded shapes",
        mood: "calm, dependable, friendly mood" },
    harbor: { name: "Harbor Line Logistics", primary: "#1F3A5F", secondary: "#E4ECF2", accent: "#3FA7A3",
        words: "colour palette of dark sky blue, white and teal", style: "clean geometric flat illustration, thin outlines",
        mood: "precise, trustworthy, professional mood" },
    saffron: { name: "Saffron Swift Couriers", primary: "#E39B2D", secondary: "#2E2A28", accent: "#F6E7C8",
        words: "colour palette of orange, deep muted brown and cream", style: "bold flat illustration, chunky shapes",
        mood: "energetic, warm, optimistic mood" },
};
