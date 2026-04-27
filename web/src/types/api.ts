export interface UserInfo {
  user_id: number;
  login: string;
  name: string;
  role: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: UserInfo;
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
