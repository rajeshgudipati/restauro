export interface UserInfo {
  user_id: number;
  login: string;
  name: string;
  role: string;
  chain_id?: number;
  restaurant_id?: number;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  chain_id?: number;
  restaurant_id?: number;
  chain_slug?: string;
  plan?: string;
}

export interface IntakeSubmitResponse {
  intake_id: number;
  status: string;
  task_id: string;
}

export interface IntakeStatusResponse {
  intake_id: number;
  status: string;
  failure_reason?: string;
}

export interface ValidationFlag {
  level: "error" | "warning" | "info";
  field: string;
  message: string;
}

export interface IntakeValidationResponse {
  intake_id: number;
  status: string;
  score: number | null;
  flags: ValidationFlag[];
}

export interface MenuVersion {
  id: number;
  name: string;
  status: "draft" | "active" | "archived";
  restaurant_id: number;
  created_at?: string;
}

export interface ActivateVersionResponse {
  version_id: number;
  status: string;
}

export interface BomLine {
  id: number;
  menu_item_id: number;
  item_name: string;
  ingredient_name: string;
  quantity_per_portion: number;
  unit: string;
  wastage_factor: number;
  net_quantity_per_portion: number;
  ai_confidence: number;
  chef_confirmed: boolean;
  confirmed_at: string | null;
}

export interface BomResponse {
  menu_version_id: number;
  extraction_status: string;
  total_lines: number;
  confirmed_lines: number;
  high_confidence_pending: number;
  lines: BomLine[];
}

export interface BomRunStatus {
  menu_version_id: number;
  run_id?: number;
  status: string;
  total_items?: number;
  confirmed_count?: number;
  started_at?: string;
  completed_at?: string;
  failure_reason?: string;
}
