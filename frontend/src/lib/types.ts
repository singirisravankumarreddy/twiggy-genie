export interface User {
  id: string;
  full_name: string;
  email: string;
  city: string;
  address: string;
  lat: number;
  lng: number;
  diet: "veg" | "jain" | "eggetarian" | "nonveg";
  allergens: string[];
  default_budget: number;
  is_eval_user: boolean;
  preferred_language: string;
  voice_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  description_flagged: boolean;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  distance_km: number;
  eta_minutes: number;
  min_price: number | null;
  veg_dish_count: number;
  jain_dish_count: number;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  restaurant_name?: string;
  restaurant_city?: string;
  restaurant_cuisine?: string;
  restaurant_is_open?: boolean;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[] | null;
  allergen_data_known?: boolean;
  price: number;
  prep_minutes: number;
  rating: number;
  eta_minutes?: number;
  diet_compatible?: boolean;
  allergen_safe?: boolean;
  safety_note?: string | null;
}

export interface CartItem {
  dish_id: string;
  dish_name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[] | null;
  unit_price: number;
  quantity: number;
  line_total: number;
  prep_minutes: number;
  rating: number;
}

export interface Cart {
  restaurant_id: string | null;
  restaurant_name: string | null;
  restaurant_city: string | null;
  restaurant_is_open: boolean | null;
  version: number;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  tax: number;
  total: number;
  eta_minutes: number;
  free_delivery_threshold: number;
  budget_warning: string | null;
  requires_high_value_confirm: boolean;
}

export interface OrderPreview {
  ok?: boolean;
  confirmation_id: string;
  expires_at: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_is_open: boolean;
  delivery_address: string;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  tax: number;
  total: number;
  eta_minutes: number;
  requires_high_value_confirm: boolean;
  high_value_acknowledged: boolean;
  budget_exceeded: boolean;
  warnings: string[];
  message: string;
}

export interface OrderEvent {
  status: string;
  message: string;
  created_at: string;
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  veg_type: "veg" | "egg" | "nonveg";
  spice_level: number;
  unit_price: number;
  quantity: number;
  line_total: number;
  allergens: string[] | null;
}

export interface Order {
  id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED";
  delivery_address: string;
  city: string;
  subtotal: number;
  delivery_fee: number;
  tax: number;
  total: number;
  eta_minutes: number;
  notes: string;
  can_cancel: boolean;
  created_at: string;
  status_updated_at: string;
  cancelled_at: string | null;
  delivered_at: string | null;
  items: OrderItem[];
  events: OrderEvent[];
}

export interface ToolTrace {
  id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  status: "running" | "ok" | "error";
  duration_ms: number;
  summary: string;
  result_preview?: unknown;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_traces?: ToolTrace[] | null;
  cards?: Dish[] | null;
  preview?: OrderPreview | null;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ConversationDetail {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface ContextualSuggestions {
  period: string;
  greeting: string;
  subtitle: string;
  prompts: string[];
  usual_dishes: Array<{
    dish_id: string;
    dish_name: string;
    restaurant_id: string;
    restaurant_name: string;
    times_ordered: number;
    last_price: number;
  }>;
}

export interface ApiTokenSummary {
  id: string;
  label: string;
  token_prefix: string;
  expires_at: string;
  last_used_at: string | null;
  created_at: string;
}
