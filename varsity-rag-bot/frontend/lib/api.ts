export type Language = "auto" | "en" | "bn";
export type ChatRole = "user" | "assistant";
export type UserRole = "student" | "faculty" | "admin";

export interface UserProfile {
  id: string;
  student_id: string | null;
  email: string;
  full_name: string;
  role: UserRole;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
}

export interface Citation {
  evidence_id: string;
  citation_number: number;
  title: string;
  url: string | null;
  page: number | null;
  section: string | null;
  published_at?: string | null;
  status?: string | null;
  snippet: string;
}

export interface ChatTurn {
  role: ChatRole;
  content: string;
}

export type FeedbackValue = "up" | "down" | null;

export interface AnswerExplanation {
  detected_language: string;
  query_intent: string;
  retrieval_mode: string;
  retrieved_chunks: number;
  cited_sources: number;
  draft_claims: number;
  verified_claims_count: number;
  verified_claims: { text: string; quote: string; citation_number: number }[];
  note: string;
}

export interface ChatResponse {
  message_id?: string | null;
  answer: string;
  sources: Citation[];
  confidence: number | null;
  grounded: boolean;
  abstained: boolean;
  conversation_id: string;
  explanation?: AnswerExplanation | null;
}

export interface ConversationSummary {
  conversation_id: string;
  title: string;
  language: Language;
  message_count: number;
  last_message_at: string;
}

export interface ConversationMessage {
  id: string;
  language: Language;
  message: string;
  answer: string;
  sources: Citation[];
  grounded: boolean;
  feedback: FeedbackValue;
  created_at: string;
}

export interface ConversationDetailResponse {
  conversation_id: string;
  messages: ConversationMessage[];
}

export interface HealthResponse {
  status: "ok";
  document_count: number;
}

export interface AdminOverview {
  application: string;
  application_version: string;
  python_version: string;
  rag_provider: string;
  chat_model: string;
  embedding_model: string;
  vector_store: string;
  database_engine: string;
  database_status: "connected";
  user_count: number;
  chat_count: number;
  source_document_count: number;
  indexed_chunk_count: number;
  helpful_feedback_count?: number;
  unhelpful_feedback_count?: number;
}

export interface AdminChatLogItem {
  id: string;
  conversation_id: string;
  user_email: string;
  user_full_name: string;
  student_id: string | null;
  language: string;
  message: string;
  answer: string;
  grounded: boolean | null;
  feedback: FeedbackValue;
  created_at: string;
}

export interface AdminChatLogsResponse {
  logs: AdminChatLogItem[];
  total: number;
  helpful_count: number;
  unhelpful_count: number;
}

export interface ScrapeResponse {
  succeeded: number;
  skipped: number;
  failed: number;
  indexed_chunk_count: number;
  source_document_count: number;
  message: string;
}

export interface AdminDocument {
  filename: string;
  size_bytes: number;
  modified_at: string;
  managed: boolean;
  published_date?: string | null;
  effective_date?: string | null;
  expiration_date?: string | null;
  version?: string | null;
  status?: "current" | "archived" | "draft";
  notes?: string | null;
}

export interface KnowledgeGapsResponse {
  total_analyzed_chats: number;
  abstained_count: number;
  negative_feedback_count: number;
  weak_retrieval_count: number;
  abstained_queries: { id: string; message: string; language: string; created_at: string }[];
  negative_feedback_queries: { id: string; message: string; answer: string; language: string; created_at: string }[];
  top_topics: { topic: string; count: number }[];
  document_alerts: { severity: string; filename: string; issue: string; detail: string }[];
}

export interface TuitionProgramItem {
  name: string;
  level: "undergraduate" | "graduate";
  credit_hours: number;
  credit_rate: number;
  tuition_fee: number;
  total_cost: number;
  payable_at_admission: number | null;
  special_package: number | null;
}

export interface ExtraWaiverOption {
  code: string;
  label: string;
  percent: number;
  level: string;
}

export interface TuitionEstimate {
  program: string;
  level: string;
  effective_term: string;
  currency: string;
  credit_hours: number;
  credit_rate: number;
  base_tuition: number;
  non_tuition_fees: number;
  payable_at_admission: number | null;
  result_waiver_percent: number;
  extra_waiver_percent: number;
  applied_waiver_percent: number;
  applied_extra_waivers: string[];
  waiver_discount: number;
  net_tuition: number;
  estimated_total_cost: number;
  special_package_cost: number | null;
  source_title: string;
  source_url: string;
  waiver_source_url: string;
  disclaimers: string[];
}

export interface StudentProfileData {
  department: string | null;
  program: string | null;
  current_semester: number | null;
  completed_credits: number | null;
  completed_courses: string[];
  current_cgpa: number | null;
  note?: string;
}

export interface AcademicPlanResult {
  program: string;
  level: string;
  required_credits: number;
  completed_credits: number;
  remaining_credits: number;
  progress_percent: number;
  current_semester: number;
  standard_semesters: number;
  credits_per_semester: number;
  estimated_semesters_remaining: number;
  standing: { status: string; summary: string; sgpa_waiver_tier: string | null };
  course_catalog_available: boolean;
  course_catalog_note: string;
  disclaimer: string;
}

export interface CgpaResult {
  semester_credits: number;
  semester_gpa: number;
  total_credits: number;
  cumulative_cgpa: number;
  standing: { status: string; summary: string; sgpa_waiver_tier: string | null };
}

export interface AdminUsersResponse {
  users: UserProfile[];
  total: number;
}

async function authenticatedFetch(
  path: string,
  accessToken: string,
  init: RequestInit = {},
): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  headers.set("Authorization", `Bearer ${accessToken}`);
  return fetch(`${apiBaseUrl()}${path}`, { ...init, headers, cache: "no-store" });
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function apiBaseUrl(): string {
  const backendUrl = process.env.BACKEND_URL?.replace(/\/+$/, "");
  return backendUrl
    ? `${backendUrl}/api/v1`
    : process.env.NEXT_PUBLIC_API_URL ?? "/api/v1";
}

async function responseError(response: Response): Promise<ApiError> {
  let detail = `The assistant service returned HTTP ${response.status}.`;
  try {
    const errorBody: unknown = await response.json();
    if (
      typeof errorBody === "object" &&
      errorBody !== null &&
      "detail" in errorBody
    ) {
      if (typeof errorBody.detail === "string") {
        detail = errorBody.detail;
      } else if (Array.isArray(errorBody.detail)) {
        const validationMessages = errorBody.detail.flatMap((issue: unknown) => {
          if (
            typeof issue !== "object" ||
            issue === null ||
            !("msg" in issue) ||
            typeof issue.msg !== "string"
          ) {
            return [];
          }
          const location =
            "loc" in issue && Array.isArray(issue.loc)
              ? issue.loc.filter((part): part is string => typeof part === "string").join(".")
              : "";
          return [location ? `${location}: ${issue.msg}` : issue.msg];
        });
        if (validationMessages.length > 0) {
          detail = `Invalid request: ${validationMessages.join("; ")}`;
        }
      }
    }
  } catch {
    // Keep the HTTP status message when the server did not return JSON.
  }
  return new ApiError(detail, response.status);
}

export async function register(
  studentId: string,
  fullName: string,
  email: string,
  password: string,
): Promise<UserProfile> {
  const response = await fetch(`${apiBaseUrl()}/auth/register`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      student_id: studentId,
      full_name: fullName,
      email,
      password,
    }),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as UserProfile;
}

export async function login(
  identifier: string,
  password: string,
  loginType: "student" | "admin" = "student",
): Promise<TokenResponse> {
  const form = new URLSearchParams({
    username: identifier,
    password,
    login_type: loginType,
  });
  const response = await fetch(`${apiBaseUrl()}/auth/login`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body: form,
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as TokenResponse;
}

export async function getAdminOverview(
  accessToken: string,
): Promise<AdminOverview> {
  const response = await authenticatedFetch("/admin/overview", accessToken);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as AdminOverview;
}

export async function getAdminUsers(
  accessToken: string,
  offset = 0,
  limit = 50,
): Promise<AdminUsersResponse> {
  const query = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  });
  const response = await authenticatedFetch(
    `/admin/users?${query.toString()}`,
    accessToken,
  );
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as AdminUsersResponse;
}

export async function getAdminDocuments(
  accessToken: string,
): Promise<AdminDocument[]> {
  const response = await authenticatedFetch("/admin/documents", accessToken);
  if (!response.ok) throw await responseError(response);
  const data = (await response.json()) as { documents: AdminDocument[] };
  return data.documents;
}

export async function uploadAdminDocument(
  accessToken: string,
  file: File,
): Promise<AdminDocument> {
  const form = new FormData();
  form.append("file", file);
  const response = await authenticatedFetch("/admin/documents", accessToken, {
    method: "POST",
    body: form,
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as AdminDocument;
}

export async function deleteAdminDocument(
  accessToken: string,
  filename: string,
): Promise<void> {
  const response = await authenticatedFetch(
    `/admin/documents/${encodeURIComponent(filename)}`,
    accessToken,
    { method: "DELETE" },
  );
  if (!response.ok) throw await responseError(response);
}

export async function reindexAdminDocuments(
  accessToken: string,
): Promise<{ source_document_count: number; indexed_chunk_count: number; message: string }> {
  const response = await authenticatedFetch("/admin/reindex", accessToken, {
    method: "POST",
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    source_document_count: number;
    indexed_chunk_count: number;
    message: string;
  };
}

export async function scrapeAdminPages(
  accessToken: string,
): Promise<ScrapeResponse> {
  const response = await authenticatedFetch("/admin/scrape", accessToken, {
    method: "POST",
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as ScrapeResponse;
}

export async function getAdminChatLogs(
  accessToken: string,
  offset = 0,
  limit = 25,
  feedback?: "up" | "down",
): Promise<AdminChatLogsResponse> {
  const query = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  });
  if (feedback) {
    query.set("feedback", feedback);
  }
  const response = await authenticatedFetch(
    `/admin/chats?${query.toString()}`,
    accessToken,
  );
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as AdminChatLogsResponse;
}

export async function getConversations(
  accessToken: string,
): Promise<ConversationSummary[]> {
  const response = await authenticatedFetch("/conversations", accessToken);
  if (!response.ok) throw await responseError(response);
  const data = (await response.json()) as { conversations: ConversationSummary[] };
  return data.conversations;
}

export async function getConversation(
  accessToken: string,
  conversationId: string,
): Promise<ConversationDetailResponse> {
  const response = await authenticatedFetch(
    `/conversations/${encodeURIComponent(conversationId)}`,
    accessToken,
  );
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as ConversationDetailResponse;
}

export async function deleteConversation(
  accessToken: string,
  conversationId: string,
): Promise<void> {
  const response = await authenticatedFetch(
    `/conversations/${encodeURIComponent(conversationId)}`,
    accessToken,
    { method: "DELETE" },
  );
  if (!response.ok) throw await responseError(response);
}

export async function submitFeedback(
  accessToken: string,
  messageId: string,
  feedback: FeedbackValue,
): Promise<{ id: string; feedback: FeedbackValue }> {
  const response = await authenticatedFetch(
    `/chat/${encodeURIComponent(messageId)}/feedback`,
    accessToken,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ feedback }),
    },
  );
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as { id: string; feedback: FeedbackValue };
}

export async function getAdminKnowledgeGaps(
  accessToken: string,
): Promise<KnowledgeGapsResponse> {
  const response = await authenticatedFetch("/admin/knowledge-gaps", accessToken);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as KnowledgeGapsResponse;
}

export async function updateAdminDocumentMetadata(
  accessToken: string,
  payload: {
    filename: string;
    status: "current" | "archived" | "draft";
    effective_date?: string | null;
    version?: string | null;
    notes?: string | null;
  },
): Promise<void> {
  const response = await authenticatedFetch("/admin/documents/metadata", accessToken, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
}

export async function getTuitionPrograms(): Promise<{
  effective_term: string;
  currency: string;
  programs: TuitionProgramItem[];
  extra_waivers: ExtraWaiverOption[];
}> {
  const response = await fetch(`${apiBaseUrl()}/tuition/programs`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    effective_term: string;
    currency: string;
    programs: TuitionProgramItem[];
    extra_waivers: ExtraWaiverOption[];
  };
}

export async function estimateTuitionApi(payload: {
  program: string;
  combined_gpa: number | null;
  without_fourth_subject: boolean;
  extra_waivers: string[];
}): Promise<TuitionEstimate> {
  const response = await fetch(`${apiBaseUrl()}/tuition/estimate`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as TuitionEstimate;
}

export async function getStudentProfile(
  accessToken: string,
): Promise<StudentProfileData> {
  const response = await authenticatedFetch("/academic/profile", accessToken);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as StudentProfileData;
}

export async function saveStudentProfile(
  accessToken: string,
  payload: StudentProfileData,
): Promise<StudentProfileData> {
  const response = await authenticatedFetch("/academic/profile", accessToken, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as StudentProfileData;
}

export async function getAcademicPlanApi(payload: {
  program: string;
  completed_credits: number;
  current_semester: number;
  credits_per_semester: number;
  current_cgpa: number | null;
}): Promise<AcademicPlanResult> {
  const response = await fetch(`${apiBaseUrl()}/academic/plan`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as AcademicPlanResult;
}

export async function calculateCgpaApi(payload: {
  courses: { course_code: string; credits: number; grade_point: number }[];
  prior_credits: number;
  prior_cgpa: number | null;
}): Promise<CgpaResult> {
  const response = await fetch(`${apiBaseUrl()}/academic/cgpa`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as CgpaResult;
}

export interface AdmissionCheckResult {
  program: string;
  education_track: string;
  eligible: boolean;
  status_label: string;
  met_requirements: string[];
  missing_requirements: string[];
  notes: string[];
  next_steps: string[];
  sources: { title: string; url: string }[];
}

export async function checkAdmissionEligibilityApi(
  payload: Record<string, unknown>,
): Promise<AdmissionCheckResult> {
  const response = await fetch(`${apiBaseUrl()}/admission/check`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as AdmissionCheckResult;
}

export interface UserDocumentItem {
  id: string;
  filename: string;
  file_type: string;
  size_bytes: number;
  page_count: number;
  created_at: string;
}

export async function listUserDocuments(accessToken: string): Promise<UserDocumentItem[]> {
  const response = await authenticatedFetch("/documents", accessToken);
  if (!response.ok) throw await responseError(response);
  const data = (await response.json()) as { documents: UserDocumentItem[] };
  return data.documents;
}

export async function uploadUserDocumentApi(
  accessToken: string,
  file: File,
): Promise<UserDocumentItem> {
  const form = new FormData();
  form.append("file", file);
  const response = await authenticatedFetch("/documents/upload", accessToken, {
    method: "POST",
    body: form,
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as UserDocumentItem;
}

export async function deleteUserDocumentApi(
  accessToken: string,
  documentId: string,
): Promise<void> {
  const response = await authenticatedFetch(`/documents/${encodeURIComponent(documentId)}`, accessToken, {
    method: "DELETE",
  });
  if (!response.ok) throw await responseError(response);
}

export async function askUserDocumentApi(
  accessToken: string,
  documentId: string,
  question: string,
  language: "en" | "bn" = "en",
): Promise<{ answer: string; filename: string; citations: { page: number; snippet: string }[] }> {
  const response = await authenticatedFetch("/documents/ask", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_id: documentId, question, language }),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    answer: string;
    filename: string;
    citations: { page: number; snippet: string }[];
  };
}

export async function translateTextApi(
  accessToken: string,
  text: string,
  direction: "en_to_bn" | "bn_to_en",
  explainTerms: boolean,
): Promise<{ translated_text: string; disclaimer: string }> {
  const response = await authenticatedFetch("/tools/translate", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, direction, explain_terms: explainTerms }),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as { translated_text: string; disclaimer: string };
}

export async function runResearchApi(
  accessToken: string,
  topic: string,
  mode: "explore" | "methodology" | "questions" | "summarize_doc",
  documentId?: string | null,
): Promise<{ content: string; disclaimer: string; source_document: string | null }> {
  const response = await authenticatedFetch("/tools/research", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ topic, mode, document_id: documentId || null }),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    content: string;
    disclaimer: string;
    source_document: string | null;
  };
}

export interface NoticeItem {
  id: string;
  title: string;
  category: string;
  body: string;
  published_date: string | null;
  event_date: string | null;
  source_url: string | null;
}

export async function getCampusNotices(category?: string): Promise<{
  notices: NoticeItem[];
  official_links: { title: string; url: string }[];
  note: string;
}> {
  const qs = category ? `?category=${encodeURIComponent(category)}` : "";
  const response = await fetch(`${apiBaseUrl()}/campus/notices${qs}`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    notices: NoticeItem[];
    official_links: { title: string; url: string }[];
    note: string;
  };
}

export async function getCampusLocations(): Promise<{
  campus_address: string;
  locations: { name: string; category: string; location: string; details: string; source_url: string }[];
}> {
  const response = await fetch(`${apiBaseUrl()}/campus/locations`, {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    campus_address: string;
    locations: { name: string; category: string; location: string; details: string; source_url: string }[];
  };
}

export interface TicketItem {
  id: string;
  ticket_code: string;
  category: string;
  subject: string;
  description: string;
  status: string;
  admin_response: string | null;
  created_at: string;
  user_name?: string;
  user_email?: string;
  student_id?: string | null;
}

export async function getMyTickets(accessToken: string): Promise<TicketItem[]> {
  const response = await authenticatedFetch("/campus/tickets", accessToken);
  if (!response.ok) throw await responseError(response);
  const data = (await response.json()) as { tickets: TicketItem[] };
  return data.tickets;
}

export async function createTicketApi(
  accessToken: string,
  payload: { category: string; subject: string; description: string },
): Promise<TicketItem> {
  const response = await authenticatedFetch("/campus/tickets", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as TicketItem;
}

export interface TimetableItem {
  id: string;
  course_code: string;
  course_title: string;
  day_of_week: string;
  start_time: string;
  end_time: string;
  room: string | null;
}

export async function getTimetableApi(accessToken: string): Promise<{
  entries: TimetableItem[];
  conflicts: { day_of_week: string; course_a: string; course_b: string }[];
}> {
  const response = await authenticatedFetch("/productivity/timetable", accessToken);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    entries: TimetableItem[];
    conflicts: { day_of_week: string; course_a: string; course_b: string }[];
  };
}

export async function addTimetableEntryApi(
  accessToken: string,
  payload: Omit<TimetableItem, "id">,
): Promise<TimetableItem> {
  const response = await authenticatedFetch("/productivity/timetable", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as TimetableItem;
}

export async function deleteTimetableEntryApi(
  accessToken: string,
  entryId: string,
): Promise<void> {
  const response = await authenticatedFetch(`/productivity/timetable/${encodeURIComponent(entryId)}`, accessToken, {
    method: "DELETE",
  });
  if (!response.ok) throw await responseError(response);
}

export async function runExamPrepApi(
  accessToken: string,
  payload: { topic: string; mode: string; difficulty: string; document_id?: string | null },
): Promise<{ content: string; disclaimer: string }> {
  const response = await authenticatedFetch("/productivity/exam-prep", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as { content: string; disclaimer: string };
}

export async function runCareerRoadmapApi(
  accessToken: string,
  payload: { department: string; target_role: string; current_semester: number },
): Promise<{ content: string; disclaimer: string; eu_career_office: string }> {
  const response = await authenticatedFetch("/productivity/career-roadmap", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    content: string;
    disclaimer: string;
    eu_career_office: string;
  };
}

export interface PolicyDiffResult {
  left_label: string;
  right_label: string;
  similarity_ratio: number;
  added_count: number;
  removed_count: number;
  modified_count: number;
  added: string[];
  removed: string[];
  modified: { before: string; after: string }[];
  note: string;
}

export async function compareAdminDocumentsApi(
  accessToken: string,
  leftFilename: string,
  rightFilename: string,
): Promise<PolicyDiffResult> {
  const response = await authenticatedFetch("/admin/documents/compare", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ left_filename: leftFilename, right_filename: rightFilename }),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as PolicyDiffResult;
}

export interface SourceReliabilityResponse {
  total: number;
  healthy_count: number;
  degraded_count: number;
  warning_count: number;
  archived_count: number;
  sources: {
    filename: string;
    status: string;
    health: string;
    issue: string | null;
    source_url: string | null;
    last_verified: string;
  }[];
}

export async function getAdminSourceReliability(
  accessToken: string,
): Promise<SourceReliabilityResponse> {
  const response = await authenticatedFetch("/admin/source-reliability", accessToken);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as SourceReliabilityResponse;
}

export interface ReviewTaskItem {
  chat_log_id: string;
  issue_type: string;
  status: "open" | "resolved";
  admin_notes: string | null;
  message: string;
  answer: string;
  language: string;
  created_at: string;
}

export async function getAdminReviewTasks(accessToken: string): Promise<{
  open_count: number;
  resolved_count: number;
  tasks: ReviewTaskItem[];
}> {
  const response = await authenticatedFetch("/admin/review-tasks", accessToken);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    open_count: number;
    resolved_count: number;
    tasks: ReviewTaskItem[];
  };
}

export async function resolveAdminReviewTask(
  accessToken: string,
  chatLogId: string,
  status: "open" | "resolved",
  adminNotes: string,
): Promise<void> {
  const response = await authenticatedFetch(`/admin/review-tasks/${encodeURIComponent(chatLogId)}`, accessToken, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status, admin_notes: adminNotes }),
  });
  if (!response.ok) throw await responseError(response);
}

export async function createAdminNoticeApi(
  accessToken: string,
  payload: {
    title: string;
    category: string;
    body: string;
    event_date?: string | null;
    source_url?: string | null;
  },
): Promise<void> {
  const response = await authenticatedFetch("/admin/notices", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw await responseError(response);
}

export async function deleteAdminNoticeApi(
  accessToken: string,
  noticeId: string,
): Promise<void> {
  const response = await authenticatedFetch(`/admin/notices/${encodeURIComponent(noticeId)}`, accessToken, {
    method: "DELETE",
  });
  if (!response.ok) throw await responseError(response);
}

export async function getAdminTicketsApi(accessToken: string): Promise<TicketItem[]> {
  const response = await authenticatedFetch("/admin/tickets", accessToken);
  if (!response.ok) throw await responseError(response);
  const data = (await response.json()) as { tickets: TicketItem[] };
  return data.tickets;
}

export async function updateAdminTicketApi(
  accessToken: string,
  ticketId: string,
  status: "open" | "in_progress" | "resolved",
  adminResponse: string,
): Promise<void> {
  const response = await authenticatedFetch(`/admin/tickets/${encodeURIComponent(ticketId)}`, accessToken, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status, admin_response: adminResponse }),
  });
  if (!response.ok) throw await responseError(response);
}

export async function interpretRegulationApi(
  accessToken: string,
  question: string,
  language: "en" | "bn" = "en",
): Promise<{
  question: string;
  interpretation: string;
  sources: { citation_number: number; title: string; section: string | null; url: string | null; snippet: string }[];
  disclaimer: string;
}> {
  const response = await authenticatedFetch("/tools/interpret-regulation", accessToken, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, language }),
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as {
    question: string;
    interpretation: string;
    sources: { citation_number: number; title: string; section: string | null; url: string | null; snippet: string }[];
    disclaimer: string;
  };
}

export interface StudentDashboardData {
  student: { full_name: string; student_id: string | null; email: string; role: string };
  profile: {
    department: string | null;
    program: string | null;
    current_semester: number | null;
    completed_credits: number | null;
    current_cgpa: number | null;
  };
  academic_plan: AcademicPlanResult | null;
  timetable: TimetableItem[];
  timetable_conflicts: { day_of_week: string; course_a: string; course_b: string }[];
  uploaded_document_count: number;
  open_ticket_count: number;
  total_ticket_count: number;
  recent_notices: { id: string; title: string; category: string; published_date: string | null; event_date: string | null }[];
  disclaimer: string;
}

export async function getStudentDashboardApi(
  accessToken: string,
): Promise<StudentDashboardData> {
  const response = await authenticatedFetch("/academic/dashboard", accessToken);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as StudentDashboardData;
}

export interface ObservabilityMetrics {
  sample_size: number;
  avg_latency_ms: number | null;
  p50_latency_ms: number | null;
  p95_latency_ms: number | null;
  grounding_rate: number;
  abstention_rate: number;
  helpful_count: number;
  unhelpful_count: number;
  language_breakdown: Record<string, number>;
  daily_volume: { date: string; count: number }[];
}

export async function getAdminObservability(
  accessToken: string,
): Promise<ObservabilityMetrics> {
  const response = await authenticatedFetch("/admin/observability", accessToken);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as ObservabilityMetrics;
}

export interface KnowledgeAnalyticsData {
  analyzed_chats: number;
  most_cited_documents: { title: string; citations: number }[];
  topic_matrix: { topic: string; total: number; grounded: number; abstained: number; abstention_rate: number }[];
  top_questions: { question: string; count: number }[];
}

export async function getAdminKnowledgeAnalytics(
  accessToken: string,
): Promise<KnowledgeAnalyticsData> {
  const response = await authenticatedFetch("/admin/knowledge-analytics", accessToken);
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as KnowledgeAnalyticsData;
}

export interface EvalRunItem {
  id: string;
  modes: string[];
  case_count: number;
  results: Record<
    string,
    {
      answerable_queries: number;
      source_recall_at_6: number;
      section_recall_at_6: number;
      mrr: number;
      p95_latency_ms: number;
    }
  >;
  created_at: string;
}

export async function listAdminEvals(accessToken: string): Promise<EvalRunItem[]> {
  const response = await authenticatedFetch("/admin/evals", accessToken);
  if (!response.ok) throw await responseError(response);
  const data = (await response.json()) as { runs: EvalRunItem[] };
  return data.runs;
}

export async function triggerAdminEval(
  accessToken: string,
  maxCases = 30,
): Promise<EvalRunItem> {
  const response = await authenticatedFetch(`/admin/evals?max_cases=${maxCases}`, accessToken, {
    method: "POST",
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as EvalRunItem;
}

export async function getCurrentUser(
  accessToken: string,
): Promise<UserProfile> {
  const response = await fetch(`${apiBaseUrl()}/auth/me`, {
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    cache: "no-store",
  });
  if (!response.ok) throw await responseError(response);
  return (await response.json()) as UserProfile;
}

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${apiBaseUrl()}/health`, {
    method: "GET",
    signal,
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`The assistant service returned HTTP ${response.status}.`);
  }
  return (await response.json()) as HealthResponse;
}

export async function sendChat(
  message: string,
  language: Language,
  conversationId: string,
  accessToken: string,
  signal?: AbortSignal,
): Promise<ChatResponse> {
  const response = await fetch(`${apiBaseUrl()}/chat`, {
    method: "POST",
    signal,
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({
      message,
      conversation_id: conversationId,
      language,
    }),
  });

  if (!response.ok) throw await responseError(response);

  return (await response.json()) as ChatResponse;
}
