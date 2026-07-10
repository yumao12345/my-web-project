const PAGE_SIZE = 30;
const IP_COLUMNS = [
  { key: "sourceId", label: "id" },
  { key: "bookName", label: "原书名" },
  { key: "lengthType", label: "篇幅类型" },
  { key: "wordCount", label: "原书字数" },
  { key: "channel", label: "频道" },
  { key: "tags", label: "标签" },
  { key: "summary", label: "原书简介" },
  { key: "protagonist", label: "主角名" },
  { key: "rating2026", label: "新评级2026" },
  { key: "genderVersion", label: "性转or原书" },
  { key: "fullTextLink", label: "全文链接" },
];

const API = {
  me: "/api/me",
  login: "/api/auth/login",
  logout: "/api/auth/logout",
  registerWriter: "/api/auth/register-writer",
  editors: "/api/editors",
  ips: "/api/ips",
  curatedIps: "/api/curated-ips",
  importIps: "/api/import/ips",
  importCurated: "/api/import/curated",
  clearIps: "/api/ips",
  exportIps: "/api/export/ips",
  submissions: "/api/submissions",
  ipComments: (ipId) => `/api/ips/${ipId}/comments`,
  dashboard: "/api/dashboard",
  profile: "/api/profile",
  users: "/api/users",
  adminUsers: "/api/admin/users",
  messages: "/api/messages",
  messagesRead: "/api/messages/read",
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

const state = {
  currentUser: null,
  activeRole: "",
  currentView: "home",
  profileTarget: null,
  activeIpId: "",
  selectedCuratedEditorId: "",
  filters: { channel: "", rating2026: "", bookName: "" },
  editors: [],
  ips: [],
  curatedIps: [],
  submissions: [],
  messages: [],
  collaboration: { ipId: "", ipTitle: "", comments: [] },
  dashboard: { metrics: { ownedIpCount: 0, receivedSubmissionCount: 0, selfSubmissionCount: 0 }, projects: [], submissions: [] },
  pagination: { total: 0, page: 1, pageSize: PAGE_SIZE, channels: [], ratings: [] },
  loginMode: "admin",
  profileData: null,
  loading: false,
};

let filterTimer = null;

const elements = {
  navButtons: $$(".nav-button"),
  subnavButtons: $$(".subnav-button"),
  ipNavToggle: $("#ipNavToggle"),
  ipSubnav: $("#ipSubnav"),
  views: $$(".view"),
  entryButtons: $$("button[data-role]"),
  homeScrollButtons: $$("[data-scroll-target]"),
  messageButton: $("#messageButton"),
  messageBadge: $("#messageBadge"),
  userBadge: $("#userBadge"),
  logoutButton: $("#logoutButton"),
  loginModal: $("#loginModal"),
  closeLogin: $("#closeLogin"),
  loginForm: $("#loginForm"),
  loginTitle: $("#loginTitle"),
  loginKicker: $("#loginKicker"),
  penNameWrap: $("#penNameWrap"),
  penNameInput: $("#penNameInput"),
  emailWrap: $("#emailWrap"),
  emailInput: $("#emailInput"),
  usernameWrap: $("#usernameWrap"),
  usernameInput: $("#usernameInput"),
  passwordWrap: $("#passwordWrap"),
  passwordInput: $("#passwordInput"),
  loginMessage: $("#loginMessage"),
  loginSubmit: $("#loginSubmit"),
  writerRegisterButton: $("#writerRegisterButton"),
  ipImportPanel: $("#ipImportPanel"),
  feishuLink: $("#feishuLink"),
  ipFileInput: $("#ipFileInput"),
  ipFileName: $("#ipFileName"),
  ipPasteArea: $("#ipPasteArea"),
  importIpButton: $("#importIpButton"),
  importIpFileButton: $("#importIpFileButton"),
  importIpPasteButton: $("#importIpPasteButton"),
  importIpLinkButton: $("#importIpLinkButton"),
  exportIpButton: $("#exportIpButton"),
  clearIpButton: $("#clearIpButton"),
  importMessage: $("#importMessage"),
  channelFilter: $("#channelFilter"),
  ratingFilter: $("#ratingFilter"),
  bookSearchInput: $("#bookSearchInput"),
  resetFilterButton: $("#resetFilterButton"),
  filterMessage: $("#filterMessage"),
  ipCount: $("#ipCount"),
  ipTableBody: $("#ipTableBody"),
  ipEmptyState: $("#ipEmptyState"),
  pagination: $("#pagination"),
  curatedCount: $("#curatedCount"),
  editorChoiceBar: $("#editorChoiceBar"),
  curatedImportPanel: $("#curatedImportPanel"),
  curatedEditorTitle: $("#curatedEditorTitle"),
  curatedFileInput: $("#curatedFileInput"),
  curatedFileName: $("#curatedFileName"),
  curatedSourceInput: $("#curatedSourceInput"),
  curatedPasteArea: $("#curatedPasteArea"),
  importCuratedButton: $("#importCuratedButton"),
  importCuratedFileButton: $("#importCuratedFileButton"),
  importCuratedPasteButton: $("#importCuratedPasteButton"),
  curatedMessage: $("#curatedMessage"),
  curatedTableBody: $("#curatedTableBody"),
  curatedEmptyState: $("#curatedEmptyState"),
  submissionTableBody: $("#submissionTableBody"),
  submissionEmptyState: $("#submissionEmptyState"),
  backendList: $("#backendList"),
  profileContent: $("#profileContent"),
  ownedIpMetric: $("#ownedIpMetric"),
  receivedSubmissionMetric: $("#receivedSubmissionMetric"),
  selfSubmissionMetric: $("#selfSubmissionMetric"),
  adminLocked: $("#adminLocked"),
  adminPanel: $("#adminPanel"),
  editorForm: $("#editorForm"),
  editorName: $("#editorName"),
  editorEmail: $("#editorEmail"),
  editorPassword: $("#editorPassword"),
  adminEditorTable: $("#adminEditorTable"),
  uploadModal: $("#uploadModal"),
  closeUpload: $("#closeUpload"),
  scriptUploadForm: $("#scriptUploadForm"),
  uploadIpTitle: $("#uploadIpTitle"),
  scriptFileInput: $("#scriptFileInput"),
  scriptNote: $("#scriptNote"),
  uploadMessage: $("#uploadMessage"),
  feedbackModal: $("#feedbackModal"),
  closeFeedback: $("#closeFeedback"),
  feedbackForm: $("#feedbackForm"),
  feedbackTitle: $("#feedbackTitle"),
  feedbackSubmissionTitle: $("#feedbackSubmissionTitle"),
  feedbackReason: $("#feedbackReason"),
  feedbackMessage: $("#feedbackMessage"),
  feedbackSubmit: $("#feedbackSubmit"),
  messageModal: $("#messageModal"),
  closeMessages: $("#closeMessages"),
  messageList: $("#messageList"),
  collaborationModal: $("#collaborationModal"),
  closeCollaboration: $("#closeCollaboration"),
  collaborationTitle: $("#collaborationTitle"),
  collaborationIpTitle: $("#collaborationIpTitle"),
  collaborationList: $("#collaborationList"),
  collaborationForm: $("#collaborationForm"),
  collaborationBody: $("#collaborationBody"),
  collaborationMessage: $("#collaborationMessage"),
};

function setText(el, value) {
  if (el) el.textContent = value ?? "";
}

async function apiFetch(path, options = {}) {
  const isFormData = options.body instanceof FormData;
  const response = await fetch(path, {
    credentials: "include",
    headers: isFormData ? { ...(options.headers || {}) } : {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const message = data?.error || data?.message || "请求失败";
    throw new Error(message);
  }
  return data;
}

function getCurrentOwnerName() {
  return state.currentUser?.displayName || state.currentUser?.username || "";
}

function isEditorLike() {
  return state.currentUser?.role === "editor" || state.currentUser?.role === "admin";
}

function isWriter() {
  return state.currentUser?.role === "writer";
}

function getIpTitle(ip) {
  return ip?.bookName || ip?.sourceId || "未命名IP";
}

function getIpLink(ip) {
  return ip?.fullTextLink || ip?.sourceLink || "#";
}

function cleanCellText(value) {
  return String(value ?? "")
    .replace(/&amp;#10;|&#10;|&#x0A;|\\n/gi, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function getLatestSubmissionForIp(ipId) {
  return [...state.submissions]
    .filter((submission) => submission.ipId === ipId)
    .sort((left, right) => {
      const leftTime = new Date(left.updatedAt || left.createdAt || 0).getTime();
      const rightTime = new Date(right.updatedAt || right.createdAt || 0).getTime();
      return rightTime - leftTime;
    })[0] || null;
}

function canOpenCollaboration(ip) {
  if (!state.currentUser) return false;
  if (isEditorLike()) return true;
  return isWriter() && Boolean(getLatestSubmissionForIp(ip.id));
}

function createCell(value, className = "") {
  const cell = document.createElement("td");
  if (className) cell.className = className;
  cell.textContent = cleanCellText(value);
  return cell;
}

function createRowCell(value, className = "") {
  const cell = document.createElement("div");
  cell.className = `ip-row-cell${className ? ` ${className}` : ""}`;
  cell.textContent = cleanCellText(value);
  return cell;
}

function setImportStatus(target, message, kind = "") {
  target.textContent = message;
  target.classList.toggle("success", kind === "success");
  target.classList.toggle("error", kind === "error");
}

function updateChosenFileName(target, file) {
  if (target) target.textContent = file ? file.name : "未选择文件";
}

function getSubmissionStatusText(status) {
  const map = {
    pending: "待审核",
    initial_passed: "初审通过",
    reviewing: "初审通过",
    review_rejected: "复审驳回",
    returned: "退回修改",
    signable: "可签约",
    signed: "可签约",
  };
  return map[status] || status || "待审核";
}

function getProjectStatusText(status) {
  const map = {
    "待分配": "待分配",
    "已分配编辑": "已归属编辑",
    "已提交": "已收到稿件",
    "退回修改": "驳回",
    "初审通过": "初审通过",
    "复审驳回": "复审驳回",
    "可签约": "可签约",
  };
  return map[status] || status || "待分配";
}

function canHandleSubmission(submission) {
  return state.currentUser?.role === "admin" || (isEditorLike() && submission.receiverId === state.currentUser?.id);
}

function getRoleText(role) {
  return ({ admin: "管理员", editor: "编辑", writer: "编剧" })[role] || "用户";
}

function getDisplayName(user) {
  return user?.displayName || user?.username || "未命名用户";
}

function getProfileInitial(user) {
  return getDisplayName(user).trim().slice(0, 1).toUpperCase() || "七";
}

function countSubmissionsByStatus(submissions, status) {
  return submissions.filter((item) => item.status === status).length;
}

function renderProfileSubmissionItems(submissions, emptyText) {
  if (!submissions.length) {
    return `<div class="profile-empty">${emptyText}</div>`;
  }
  return submissions.slice(0, 8).map((item) => `
    <article class="profile-submission-item">
      <div>
        <strong>${escapeXml(item.ipTitle || item.bookName || "未命名IP")}</strong>
        <span>${escapeXml(item.fileName || "未命名稿件")}</span>
      </div>
      <div class="profile-submission-meta">
        <span class="profile-status status-${getSafeStatusClass(item.status)}">${escapeXml(getSubmissionStatusText(item.status))}</span>
        <time>${escapeXml(item.updatedAt || item.createdAt || "")}</time>
      </div>
    </article>
  `).join("");
}

function getSafeStatusClass(status) {
  return String(status || "pending").replace(/[^a-z0-9_-]/gi, "") || "pending";
}

function escapeXml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

function decodeXml(value) {
  return value
    .replaceAll("&lt;", "<")
    .replaceAll("&gt;", ">")
    .replaceAll("&amp;", "&")
    .replaceAll("&quot;", '"')
    .replaceAll("&apos;", "'");
}

function detectDelimiter(headerLine) {
  if (headerLine.includes("\t")) return "\t";
  if (headerLine.includes(",")) return ",";
  if (headerLine.includes("｜")) return "｜";
  return ",";
}

function splitTableLine(line, delimiter) {
  const result = [];
  let current = "";
  let insideQuotes = false;
  for (let index = 0; index < line.length; index += 1) {
    const char = line[index];
    const next = line[index + 1];
    if (char === '"') {
      if (insideQuotes && next === '"') {
        current += '"';
        index += 1;
      } else {
        insideQuotes = !insideQuotes;
      }
      continue;
    }
    if (!insideQuotes && char === delimiter) {
      result.push(current);
      current = "";
      continue;
    }
    current += char;
  }
  result.push(current);
  return result.map((cell) => cell.trim());
}

function normalizeHeaderName(value) {
  return String(value ?? "")
    .replace(/^\uFEFF/, "")
    .replace(/\s+/g, "")
    .trim()
    .toLowerCase();
}

function parseDelimitedRows(text) {
  const normalizedText = text.replace(/\r\n/g, "\n").replace(/\r/g, "\n").trim();
  if (!normalizedText) return [];
  const lines = normalizedText.split("\n").filter((line) => line.trim());
  if (!lines.length) return [];
  const delimiter = detectDelimiter(lines[0]);
  return lines.map((line) => splitTableLine(line, delimiter));
}

async function unzipStoredOrDeflated(buffer) {
  const view = new DataView(buffer);
  const files = new Map();
  let offset = 0;

  while (offset + 30 <= view.byteLength) {
    const signature = view.getUint32(offset, true);
    if (signature !== 0x04034b50) break;
    const compression = view.getUint16(offset + 8, true);
    const compressedSize = view.getUint32(offset + 18, true);
    const fileNameLength = view.getUint16(offset + 26, true);
    const extraLength = view.getUint16(offset + 28, true);
    const nameStart = offset + 30;
    const dataStart = nameStart + fileNameLength + extraLength;
    const nameBytes = new Uint8Array(buffer, nameStart, fileNameLength);
    const fileName = new TextDecoder().decode(nameBytes);
    const compressed = new Uint8Array(buffer, dataStart, compressedSize);

    let content;
    if (compression === 0) {
      content = compressed;
    } else if (compression === 8) {
      const stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
      const response = new Response(stream);
      content = new Uint8Array(await response.arrayBuffer());
    } else {
      throw new Error(`不支持的压缩方式：${compression}`);
    }

    files.set(fileName, content);
    offset = dataStart + compressedSize;
  }

  return files;
}

function parseSharedStrings(xml) {
  if (!xml) return [];
  const text = new TextDecoder().decode(xml);
  const items = [...text.matchAll(/<si[\s\S]*?<\/si>/g)];
  return items.map((item) => [...item[0].matchAll(/<t[^>]*>([\s\S]*?)<\/t>/g)].map((match) => decodeXml(match[1])).join(""));
}

function resolveFirstSheetPath(files) {
  const workbookXml = files.get("xl/workbook.xml");
  const relsXml = files.get("xl/_rels/workbook.xml.rels");
  if (!workbookXml || !relsXml) throw new Error("XLSX 文件缺少必要结构。");
  const workbookText = new TextDecoder().decode(workbookXml);
  const relsText = new TextDecoder().decode(relsXml);
  const firstSheet = workbookText.match(/<sheet[^>]*r:id="([^"]+)"/);
  if (!firstSheet) throw new Error("XLSX 文件未找到工作表。");
  const rel = relsText.match(new RegExp(`<Relationship[^>]*Id="${escapeXml(firstSheet[1])}"[^>]*Target="([^"]+)"`));
  if (!rel) throw new Error("XLSX 文件未找到工作表路径。");
  return `xl/${rel[1].replace(/^\//, "")}`;
}

function columnNameToIndex(cellRef) {
  const letters = cellRef.replace(/[0-9]/g, "");
  let index = 0;
  for (const char of letters) index = index * 26 + (char.toUpperCase().charCodeAt(0) - 64);
  return index - 1;
}

function parseSheetRows(sheetXml, sharedStrings) {
  const rows = [];
  const text = new TextDecoder().decode(sheetXml);
  const rowMatches = [...text.matchAll(/<row[^>]*>([\s\S]*?)<\/row>/g)];
  for (const rowMatch of rowMatches) {
    const cells = [];
    const cellMatches = [...rowMatch[1].matchAll(/<c([^>]*)>([\s\S]*?)<\/c>/g)];
    for (const cellMatch of cellMatches) {
      const attrs = cellMatch[1];
      const body = cellMatch[2];
      const ref = attrs.match(/r="([^"]+)"/)?.[1] || "";
      const columnIndex = columnNameToIndex(ref);
      const type = attrs.match(/t="([^"]+)"/)?.[1] || "";
      const value = body.match(/<v[^>]*>([\s\S]*?)<\/v>/)?.[1] || "";
      const inlineText = body.match(/<is>([\s\S]*?)<\/is>/)?.[1] || "";
      let cellValue = "";
      if (type === "s") cellValue = sharedStrings[Number(value)] || "";
      else if (type === "inlineStr") cellValue = decodeXml((inlineText.match(/<t[^>]*>([\s\S]*?)<\/t>/)?.[1]) || "");
      else cellValue = decodeXml(value);
      cells[columnIndex] = cellValue;
    }
    rows.push(cells.map((cell) => cell ?? ""));
  }
  return rows;
}

async function parseXlsxRows(file) {
  const arrayBuffer = await file.arrayBuffer();
  const files = await unzipStoredOrDeflated(arrayBuffer);
  const sharedStrings = parseSharedStrings(files.get("xl/sharedStrings.xml"));
  const sheetPath = resolveFirstSheetPath(files);
  const sheetXml = files.get(sheetPath) || files.get("xl/worksheets/sheet1.xml");
  if (!sheetXml) throw new Error("XLSX 文件中缺少第一个工作表。");
  return parseSheetRows(sheetXml, sharedStrings);
}

async function readImportedRows(file, pastedText) {
  if (file) {
    const extension = file.name.split(".").pop().toLowerCase();
    if (extension === "xlsx") return parseXlsxRows(file);
    if (extension === "xls") throw new Error("当前版本暂不支持旧版 .xls，请另存为 .xlsx 后上传。");
    return parseDelimitedRows(await file.text());
  }
  return parseDelimitedRows(pastedText);
}

function buildIpRows(tableRows, sourceLink) {
  const rows = tableRows.filter((row) => row.some((cell) => String(cell ?? "").trim()));
  if (rows.length < 2) return [];
  const headers = rows[0].map((header) => normalizeHeaderName(header));
  const headerAliases = {
    sourceId: ["id", "ID", "书籍id", "书籍ID"],
    protagonist: ["主角名", "原书主角名"],
    rating2026: ["新评级", "评级2026"],
    genderVersion: ["性转/原书", "性转或原书"],
    fullTextLink: ["全文链接", "原文链接", "链接"],
  };
  const columnIndexes = IP_COLUMNS.reduce((map, column) => {
    const labels = [column.label, column.key, ...(headerAliases[column.key] || [])].map((label) => normalizeHeaderName(label));
    map[column.key] = headers.findIndex((header) => labels.includes(header));
    return map;
  }, {});
  return rows.slice(1).reduce((validRows, values) => {
    const row = { sourceLink };
    IP_COLUMNS.forEach((column) => {
      const valueIndex = columnIndexes[column.key];
      row[column.key] = valueIndex >= 0 ? String(values[valueIndex] ?? "").trim() : "";
    });
    if (row.sourceId) validRows.push(row);
    return validRows;
  }, []);
}

async function uploadImportedRows({ file, pastedText, sourceLink, targetMessage, kind, endpoint, extraBody = {} }) {
  if (!file && !pastedText.trim() && !sourceLink.trim()) {
    setImportStatus(targetMessage, "请先上传文件、粘贴内容或填写链接。", "error");
    return;
  }

  setImportStatus(targetMessage, "正在解析并导入，请稍候...");
  try {
    const rows = file || pastedText.trim() ? buildIpRows(await readImportedRows(file, pastedText), sourceLink) : [];
    const payload = {
      rows,
      sourceLink: sourceLink.trim(),
      ...extraBody,
    };
    if (kind === "link") {
      payload.link = sourceLink.trim();
    }
    const result = await apiFetch(endpoint, { method: "POST", body: JSON.stringify(payload) });
    setImportStatus(targetMessage, `已导入 ${result.count || 0} 条数据。`, "success");
    await reloadAll();
  } catch (error) {
    setImportStatus(targetMessage, error.message || "导入失败。", "error");
  }
}

function switchView(viewName) {
  state.currentView = viewName;
  if (state.currentUser?.role === "writer" && (viewName === "editor" || viewName === "admin")) {
    viewName = "home";
    state.currentView = "home";
  }
  elements.views.forEach((view) => view.classList.toggle("active", view.id === `${viewName}-view`));
  elements.navButtons.forEach((button) => button.classList.toggle("active", button.dataset.view === viewName));
  if (viewName !== "ip") elements.ipSubnav.classList.remove("open");
  renderAll();
}

function openLogin(role) {
  state.loginMode = role;
  elements.loginMessage.textContent = "";
  elements.loginMessage.classList.remove("success");
  const config = {
    writer: { title: "编剧入口", kicker: "Writer Login", showPenName: true, showEmail: true, showUsername: false, passwordLabel: "登录密码", submit: "登录", register: true },
    editor: { title: "七猫编辑入口", kicker: "Editor Login", showPenName: false, showEmail: false, showUsername: true, passwordLabel: "登录密码", submit: "登录", register: false },
    admin: { title: "管理员入口", kicker: "Admin Login", showPenName: false, showEmail: false, showUsername: false, passwordLabel: "管理员密钥", submit: "登录", register: false },
  }[role] || { title: "登录入口", kicker: "Login", showPenName: false, showEmail: false, showUsername: false, passwordLabel: "密码", submit: "登录", register: false };
  elements.loginTitle.textContent = config.title;
  elements.loginKicker.textContent = config.kicker;
  elements.penNameWrap.classList.toggle("hidden", !config.showPenName);
  elements.emailWrap.classList.toggle("hidden", !config.showEmail);
  elements.usernameWrap.classList.toggle("hidden", !config.showUsername);
  elements.passwordWrap.firstChild.textContent = config.passwordLabel;
  elements.loginSubmit.textContent = role === "writer" ? "登录" : config.submit;
  elements.writerRegisterButton.classList.toggle("hidden", !config.register);
  elements.loginModal.classList.remove("hidden");
  elements.penNameInput.value = "";
  elements.emailInput.value = "";
  elements.usernameInput.value = "";
  elements.passwordInput.value = "";
}

function closeLoginModal() {
  elements.loginModal.classList.add("hidden");
}

async function refreshMe() {
  const data = await apiFetch(API.me);
  state.currentUser = data.user;
}

function updateTopbar() {
  const isLoggedIn = Boolean(state.currentUser);
  const unreadCount = state.messages.filter((message) => !message.is_read).length;
  elements.logoutButton.classList.toggle("hidden", !isLoggedIn);
  elements.messageButton.classList.toggle("hidden", !isLoggedIn);
  elements.userBadge.classList.toggle("hidden", !isLoggedIn);
  elements.userBadge.textContent = isLoggedIn ? `${state.currentUser.displayName || state.currentUser.username} · ${({ admin: "管理员", editor: "编辑", writer: "编剧" })[state.currentUser.role]}` : "";
  elements.messageBadge.classList.toggle("hidden", unreadCount === 0);
  elements.messageBadge.textContent = String(unreadCount);
}

function renderNavigation() {
  elements.navButtons.forEach((button) => {
    const view = button.dataset.view;
    const hiddenForWriter = state.currentUser?.role === "writer" && (view === "editor" || view === "admin");
    const hiddenForGuest = !state.currentUser && (view === "profile" || view === "admin" || view === "editor" || view === "submission");
    button.classList.toggle("hidden", hiddenForWriter || hiddenForGuest);
  });
}

function renderIpImportPanel() {
  const canImport = isEditorLike();
  elements.ipImportPanel.classList.toggle("hidden", !canImport);
  elements.exportIpButton.classList.toggle("hidden", !canImport);
}

function syncSelectOptions(select, values, placeholder, selectedValue) {
  const uniqueValues = [...new Set(values.filter(Boolean))].sort((a, b) => a.localeCompare(b, "zh-CN"));
  select.innerHTML = "";
  const defaultOption = document.createElement("option");
  defaultOption.value = "";
  defaultOption.textContent = placeholder;
  select.appendChild(defaultOption);
  uniqueValues.forEach((value) => {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
    select.appendChild(option);
  });
  select.value = selectedValue || "";
}

function filteredIps() {
  return state.ips;
}

function renderFilters(filteredCount) {
  syncSelectOptions(elements.channelFilter, state.pagination.channels, "全部", state.filters.channel);
  syncSelectOptions(elements.ratingFilter, state.pagination.ratings, "全部", state.filters.rating2026);
  elements.bookSearchInput.value = state.filters.bookName || "";
  elements.filterMessage.textContent = `当前显示 ${filteredCount} 条，匹配全库 ${state.pagination.total} 条。`;
}

function createUploadCell(ip) {
  const cell = document.createElement("div");
  cell.className = "ip-row-cell upload-cell";
  const submission = getLatestSubmissionForIp(ip.id);

  const statusWrap = document.createElement("div");
  statusWrap.className = "upload-status";
  if (submission) {
    const title = document.createElement("strong");
    title.textContent = submission.fileName;
    const meta = document.createElement("span");
    meta.textContent = `${getSubmissionStatusText(submission.status)} · ${submission.updatedAt || submission.createdAt || ""}`;
    statusWrap.append(title, meta);
  } else {
    const empty = document.createElement("span");
    empty.className = "upload-empty";
    empty.textContent = isWriter() ? "未上传稿件" : "等待编剧上传";
    statusWrap.appendChild(empty);
  }

  const owner = document.createElement("div");
  owner.className = "ip-owner-status";
  owner.textContent = ip.ownerName ? `归属：${ip.ownerName}` : "暂未归属编辑";

  const actions = document.createElement("div");
  actions.className = "upload-actions";

  if (isWriter()) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "mini-button warm";
    button.textContent = submission ? "重新上传" : "上传稿件";
    button.addEventListener("click", () => openUpload(ip.id));
    actions.appendChild(button);
  }

  if (isEditorLike()) {
    const claimButton = document.createElement("button");
    claimButton.type = "button";
    claimButton.className = "mini-button";
    const ownedByMe = ip.ownerId === state.currentUser?.id;
    claimButton.textContent = ownedByMe ? "已归入名下" : ip.ownerId ? "已被认领" : "归入名下";
    claimButton.disabled = ownedByMe || Boolean(ip.ownerId && state.currentUser?.role !== "admin");
    claimButton.addEventListener("click", () => claimIp(ip.id));
    actions.appendChild(claimButton);
  }

  if (state.currentUser) {
    const collaborationButton = document.createElement("button");
    collaborationButton.type = "button";
    collaborationButton.className = "mini-button";
    collaborationButton.textContent = "协作留言";
    collaborationButton.disabled = !canOpenCollaboration(ip);
    collaborationButton.title = collaborationButton.disabled ? "编剧上传该 IP 稿件后可参与协作留言" : "查看并新增协作留言";
    collaborationButton.addEventListener("click", () => openCollaboration(ip.id));
    actions.appendChild(collaborationButton);
  }

  cell.append(statusWrap, owner, actions);
  return cell;
}

function attachVisibleRowScrollbar(scroller, track, thumb) {
  let dragging = false;
  let contentDragging = false;
  let startX = 0;
  let startLeft = 0;
  let contentStartX = 0;
  let contentStartScrollLeft = 0;

  const updateThumb = () => {
    const maxScroll = Math.max(0, scroller.scrollWidth - scroller.clientWidth);
    const trackWidth = track.clientWidth;
    if (!maxScroll || !trackWidth) {
      track.classList.remove("hidden");
      thumb.style.width = "100%";
      thumb.style.transform = "translateX(0)";
      return;
    }
    track.classList.remove("hidden");
    const thumbWidth = Math.max(72, Math.round((scroller.clientWidth / scroller.scrollWidth) * trackWidth));
    const maxLeft = Math.max(0, trackWidth - thumbWidth);
    const left = Math.round((scroller.scrollLeft / maxScroll) * maxLeft);
    thumb.style.width = `${thumbWidth}px`;
    thumb.style.transform = `translateX(${left}px)`;
  };

  const moveTo = (clientX) => {
    const thumbWidth = thumb.offsetWidth;
    const maxLeft = Math.max(0, track.clientWidth - thumbWidth);
    const nextLeft = Math.min(maxLeft, Math.max(0, startLeft + clientX - startX));
    const maxScroll = Math.max(0, scroller.scrollWidth - scroller.clientWidth);
    scroller.scrollLeft = maxLeft ? (nextLeft / maxLeft) * maxScroll : 0;
  };

  scroller.addEventListener("scroll", updateThumb);
  scroller.addEventListener("scroll", () => syncIpHeaderScroll(scroller.scrollLeft));
  scroller.addEventListener("pointerdown", (event) => {
    if (event.target.closest("button, a, input, textarea, select")) return;
    contentDragging = true;
    contentStartX = event.clientX;
    contentStartScrollLeft = scroller.scrollLeft;
    scroller.classList.add("dragging");
    scroller.setPointerCapture(event.pointerId);
  });
  scroller.addEventListener("pointermove", (event) => {
    if (!contentDragging) return;
    scroller.scrollLeft = contentStartScrollLeft - (event.clientX - contentStartX);
  });
  scroller.addEventListener("pointerup", (event) => {
    contentDragging = false;
    scroller.classList.remove("dragging");
    scroller.releasePointerCapture(event.pointerId);
  });
  scroller.addEventListener("pointercancel", () => {
    contentDragging = false;
    scroller.classList.remove("dragging");
  });
  window.addEventListener("resize", updateThumb);
  thumb.addEventListener("pointerdown", (event) => {
    dragging = true;
    startX = event.clientX;
    const matrix = new DOMMatrixReadOnly(getComputedStyle(thumb).transform);
    startLeft = matrix.m41 || 0;
    thumb.classList.add("dragging");
    thumb.setPointerCapture(event.pointerId);
  });
  thumb.addEventListener("pointermove", (event) => {
    if (!dragging) return;
    moveTo(event.clientX);
  });
  thumb.addEventListener("pointerup", (event) => {
    dragging = false;
    thumb.classList.remove("dragging");
    thumb.releasePointerCapture(event.pointerId);
  });
  thumb.addEventListener("pointercancel", () => {
    dragging = false;
    thumb.classList.remove("dragging");
  });
  window.addEventListener("pointerup", () => {
    dragging = false;
    contentDragging = false;
    thumb.classList.remove("dragging");
    scroller.classList.remove("dragging");
  });
  requestAnimationFrame(updateThumb);
}

function syncIpHeaderScroll(scrollLeft) {
  const header = document.querySelector(".ip-header-scroller");
  if (header) header.scrollLeft = scrollLeft;
}

function renderIpTable() {
  const rows = filteredIps();
  renderFilters(rows.length);
  elements.ipCount.textContent = `${state.pagination.total || rows.length} 个IP`;
  elements.ipTableBody.innerHTML = "";
  elements.ipEmptyState.classList.toggle("hidden", rows.length > 0);
  const totalPages = Math.max(1, Math.ceil((state.pagination.total || rows.length) / PAGE_SIZE));
  state.pagination.page = Math.min(state.pagination.page, totalPages);
  rows.forEach((ip, index) => {
    const rowWrap = document.createElement("div");
    rowWrap.className = "ip-table-row";
    rowWrap.setAttribute("role", "row");
    const scroller = document.createElement("div");
    scroller.className = "ip-row-scroller";
    const rowGrid = document.createElement("div");
    rowGrid.className = "ip-row-grid";
    rowGrid.setAttribute("role", "presentation");
    rowGrid.appendChild(createRowCell(index + 1));
    rowGrid.appendChild(createRowCell(ip.sourceId));
    rowGrid.appendChild(createRowCell(ip.bookName));
    rowGrid.appendChild(createRowCell(ip.lengthType));
    rowGrid.appendChild(createRowCell(ip.wordCount));
    rowGrid.appendChild(createRowCell(ip.channel));
    rowGrid.appendChild(createRowCell(ip.tags, "compact-scroll-cell"));
    rowGrid.appendChild(createRowCell(ip.summary, "summary-scroll-cell"));
    rowGrid.appendChild(createRowCell(ip.protagonist));
    rowGrid.appendChild(createRowCell(ip.rating2026));
    rowGrid.appendChild(createRowCell(ip.genderVersion));
    const linkCell = document.createElement("div");
    linkCell.className = "ip-row-cell link-cell";
    const linkUrl = getIpLink(ip);
    if (linkUrl !== "#") {
      const link = document.createElement("a");
      link.href = linkUrl;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = "查看全文";
      linkCell.appendChild(link);
    }
    rowGrid.appendChild(linkCell);
    rowGrid.appendChild(createUploadCell(ip));
    scroller.appendChild(rowGrid);
    const rowScrollbar = document.createElement("div");
    rowScrollbar.className = "ip-row-scrollbar";
    const rowThumb = document.createElement("button");
    rowThumb.type = "button";
    rowThumb.className = "ip-row-scrollbar-thumb";
    rowThumb.setAttribute("aria-label", "左右拖动查看本行更多列");
    rowScrollbar.appendChild(rowThumb);
    rowWrap.append(scroller, rowScrollbar);
    elements.ipTableBody.appendChild(rowWrap);
    attachVisibleRowScrollbar(scroller, rowScrollbar, rowThumb);
  });
  renderPagination(totalPages);
}

function renderPagination(totalPages) {
  elements.pagination.innerHTML = "";
  if (totalPages <= 1) return;
  const prev = document.createElement("button");
  prev.className = "ghost-button";
  prev.textContent = "上一页";
  prev.disabled = state.pagination.page <= 1;
  prev.addEventListener("click", async () => {
    state.pagination.page = Math.max(1, state.pagination.page - 1);
    await loadIps();
    renderIpTable();
  });
  const info = document.createElement("span");
  info.textContent = `${state.pagination.page} / ${totalPages}`;
  const next = document.createElement("button");
  next.className = "ghost-button";
  next.textContent = "下一页";
  next.disabled = state.pagination.page >= totalPages;
  next.addEventListener("click", async () => {
    state.pagination.page = Math.min(totalPages, state.pagination.page + 1);
    await loadIps();
    renderIpTable();
  });
  elements.pagination.append(prev, info, next);
}

function renderCuratedLibrary() {
  const editors = state.editors.filter((editor) => editor.role === "editor");
  if (!state.selectedCuratedEditorId || !editors.some((editor) => editor.id === state.selectedCuratedEditorId)) {
    state.selectedCuratedEditorId = state.currentUser?.role === "editor" ? state.currentUser.id : editors[0]?.id || "";
  }
  elements.editorChoiceBar.innerHTML = "";
  editors.forEach((editor) => {
    const button = document.createElement("button");
    button.className = "ghost-button";
    button.textContent = editor.username;
    button.classList.toggle("active", editor.id === state.selectedCuratedEditorId);
    button.disabled = state.currentUser?.role === "editor" && editor.id !== state.currentUser.id;
    button.addEventListener("click", () => {
      state.selectedCuratedEditorId = editor.id;
      renderAll();
    });
    elements.editorChoiceBar.appendChild(button);
  });
  const selectedEditor = editors.find((editor) => editor.id === state.selectedCuratedEditorId);
  elements.curatedEditorTitle.textContent = selectedEditor ? `${selectedEditor.username} 的严选IP库` : "编辑严选上传";
  elements.curatedImportPanel.classList.toggle("hidden", !isEditorLike() || !selectedEditor || (!state.currentUser || (state.currentUser.role === "editor" && selectedEditor?.id !== state.currentUser.id)));
  elements.curatedCount.textContent = `${state.curatedIps.filter((ip) => !state.selectedCuratedEditorId || ip.curatorId === state.selectedCuratedEditorId).length} 个严选IP`;
  elements.curatedTableBody.innerHTML = "";
  const rows = state.curatedIps.filter((ip) => !state.selectedCuratedEditorId || ip.curatorId === state.selectedCuratedEditorId);
  elements.curatedEmptyState.classList.toggle("hidden", rows.length > 0);
  rows.forEach((ip, index) => {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${index + 1}</td>
      <td>${ip.curatorName || ""}</td>
      <td>${ip.sourceId || ""}</td>
      <td>${ip.bookName || ""}</td>
      <td>${ip.lengthType || ""}</td>
      <td>${ip.channel || ""}</td>
      <td>${ip.tags || ""}</td>
      <td><a href="${getIpLink(ip)}" target="_blank" rel="noreferrer">打开</a></td>
    `;
    elements.curatedTableBody.appendChild(row);
  });
}

function renderSubmissions() {
  const rows = state.submissions;
  elements.submissionTableBody.innerHTML = "";
  elements.submissionEmptyState.classList.toggle("hidden", rows.length > 0);
  const reviewActions = [
    { action: "reject", label: "驳回" },
    { action: "initialPass", label: "初审通过" },
    { action: "reviewReject", label: "复审驳回" },
    { action: "signable", label: "可签约" },
  ];
  rows.forEach((submission) => {
    const row = document.createElement("tr");
    const historyText = (submission.reviewHistory || []).slice(-3).map((item) => `${getSubmissionStatusText(item.status)}｜${item.text}`).join("；");
    row.innerHTML = `
      <td>${submission.fileName}</td>
      <td>${submission.ipTitle}</td>
      <td>${submission.writerName}</td>
      <td>${submission.receiverName || ""}</td>
      <td>${getSubmissionStatusText(submission.status)}</td>
      <td>${submission.createdAt || ""}</td>
      <td>${historyText}</td>
    `;
    const actionCell = document.createElement("td");
    const actions = document.createElement("div");
    actions.className = "row-actions";
    const readButton = document.createElement("button");
    readButton.className = "ghost-button";
    readButton.type = "button";
    readButton.textContent = "查看";
    readButton.addEventListener("click", () => openSubmissionFile(submission));
    actions.appendChild(readButton);
    if (canHandleSubmission(submission)) {
      reviewActions.forEach(({ action, label }) => {
        const button = document.createElement("button");
        button.className = "ghost-button";
        button.type = "button";
        button.textContent = label;
        button.addEventListener("click", () => openFeedback(submission.id, action));
        actions.appendChild(button);
      });
    }
    actionCell.appendChild(actions);
    row.appendChild(actionCell);
    elements.submissionTableBody.appendChild(row);
  });
}

function renderBackend() {
  const metrics = state.dashboard.metrics || {};
  elements.ownedIpMetric.textContent = String(metrics.ownedIpCount || 0);
  elements.receivedSubmissionMetric.textContent = String(metrics.receivedSubmissionCount || 0);
  elements.selfSubmissionMetric.textContent = String(metrics.selfSubmissionCount || 0);
  elements.backendList.innerHTML = "";
  (state.dashboard.projects || []).forEach((item) => {
    const card = document.createElement("section");
    card.className = "metric-card";
    card.innerHTML = `<span>${getIpTitle(item)}</span><strong>${item.projectStatus || "待分配"}</strong>`;
    elements.backendList.appendChild(card);
  });
}

function renderAdmin() {
  const isAdmin = state.currentUser?.role === "admin";
  elements.adminLocked.classList.toggle("hidden", isAdmin);
  elements.adminPanel.classList.toggle("hidden", !isAdmin);
  if (!isAdmin) return;
  elements.adminEditorTable.innerHTML = "";
  state.editors.forEach((editor) => {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${editor.username}</td>
      <td>${editor.email || "未填写"}</td>
      <td>${editor.role === "admin" ? "管理员" : "编辑"}</td>
      <td>${editor.status || "active"}</td>
      <td></td>
    `;
    const actionCell = row.lastElementChild;
    if (editor.role !== "admin") {
      const button = document.createElement("button");
      button.className = "ghost-button";
      button.type = "button";
      button.textContent = "删除";
      button.addEventListener("click", async () => {
        await apiFetch(`${API.users}/${editor.id}`, { method: "DELETE" });
        await reloadAll();
      });
      actionCell.appendChild(button);
    }
    elements.adminEditorTable.appendChild(row);
  });
}

function renderMessages() {
  const messages = state.currentUser ? state.messages : [];
  elements.messageList.innerHTML = messages.length
    ? messages.map((message) => `<article class="message-item ${message.is_read ? "" : "unread"}"><h3>${message.title}</h3><p>${message.body}</p><small>${message.created_at || ""}</small></article>`).join("")
    : '<p class="empty-state">暂无消息。</p>';
}

function renderProfile() {
  const target = state.profileData;
  if (!state.currentUser) {
    elements.profileContent.innerHTML = '<p class="empty-state">请先登录。</p>';
    return;
  }
  const user = target?.user || state.currentUser;
  const submissions = target?.submissions || [];
  const metrics = target?.metrics || {};
  const isOwnProfile = user.id === state.currentUser.id;
  const email = user.email || "未填写";
  const notice = user.notice || "";
  const roleText = getRoleText(user.role);
  const displayName = getDisplayName(user);
  const activeCount = submissions.filter((item) => item.status !== "signed" && item.status !== "returned").length;
  const returnedCount = countSubmissionsByStatus(submissions, "returned");
  const saveForm = isOwnProfile ? `
    <section class="profile-panel profile-edit-panel">
      <div class="profile-panel-head">
        <h3>主页资料</h3>
        <p>这里的信息会展示在你的个人主页里。</p>
      </div>
      <label>联系邮箱<input id="profileEmail" type="email" value="${escapeXml(user.email || "")}" /></label>
      <label>${user.role === "writer" ? "主页留言" : "公告"}<textarea id="profileNotice" rows="5">${escapeXml(notice)}</textarea></label>
      <div class="profile-actions">
        <button class="solid-button" id="saveProfileButton" type="button">保存资料</button>
        <span class="hint-text" id="profileSaveMessage"></span>
      </div>
    </section>
  ` : `
    <section class="profile-panel">
      <div class="profile-panel-head">
        <h3>${user.role === "writer" ? "主页留言" : "主页公告"}</h3>
        <p>${notice ? "对外展示内容" : "对方暂未填写内容。"}</p>
      </div>
      <div class="profile-notice">${escapeXml(notice || "暂无内容")}</div>
    </section>
  `;
  if (user.role === "writer") {
    elements.profileContent.innerHTML = `
      <div class="profile-home">
        <section class="profile-hero">
          <div class="profile-avatar">${escapeXml(getProfileInitial(user))}</div>
          <div class="profile-hero-main">
            <p class="profile-kicker">Writer Profile</p>
            <h3>${escapeXml(displayName)}</h3>
            <div class="profile-meta-row">
              <span>${roleText}</span>
              <span>${escapeXml(email)}</span>
            </div>
          </div>
          <div class="profile-hero-note">${escapeXml(notice || "期待您的优秀作品。")}</div>
        </section>

        <section class="profile-metrics">
          <article><span>投稿数量</span><strong>${metrics.submissionCount || submissions.length || 0}</strong></article>
          <article><span>签约数量</span><strong>${metrics.signedCount || 0}</strong></article>
          <article><span>进行中</span><strong>${activeCount}</strong></article>
          <article><span>需修改</span><strong>${returnedCount}</strong></article>
        </section>

        <div class="profile-layout">
          ${saveForm}
          <section class="profile-panel profile-list-panel">
            <div class="profile-panel-head">
              <h3>最近稿件</h3>
              <p>展示最近 8 条投稿进度。</p>
            </div>
            <div class="profile-submission-list">
              ${renderProfileSubmissionItems(submissions, "暂无投稿记录。")}
            </div>
          </section>
        </div>
      </div>
    `;
    bindProfileSaveButton();
    return;
  }
  elements.profileContent.innerHTML = `
    <div class="profile-home">
      <section class="profile-hero">
        <div class="profile-avatar">${escapeXml(getProfileInitial(user))}</div>
        <div class="profile-hero-main">
          <p class="profile-kicker">${user.role === "admin" ? "Admin Profile" : "Editor Profile"}</p>
          <h3>${escapeXml(displayName)}</h3>
          <div class="profile-meta-row">
            <span>${roleText}</span>
            <span>${escapeXml(email)}</span>
          </div>
        </div>
        <div class="profile-hero-note">${escapeXml(notice || "暂无公告。")}</div>
      </section>

      <section class="profile-metrics">
        <article><span>处理稿件</span><strong>${metrics.receivedCount || submissions.length || 0}</strong></article>
        <article><span>通过数量</span><strong>${metrics.signedCount || 0}</strong></article>
        <article><span>审核中</span><strong>${countSubmissionsByStatus(submissions, "reviewing")}</strong></article>
        <article><span>退回修改</span><strong>${returnedCount}</strong></article>
      </section>

      <div class="profile-layout">
        ${saveForm}
        <section class="profile-panel profile-list-panel">
          <div class="profile-panel-head">
            <h3>最近稿件</h3>
            <p>快速查看最近接收和处理的稿件。</p>
          </div>
          <div class="profile-submission-list">
            ${renderProfileSubmissionItems(submissions, "暂无稿件记录。")}
          </div>
        </section>
      </div>
    </div>
  `;
  bindProfileSaveButton();
}

function bindProfileSaveButton() {
  const saveButton = $("#saveProfileButton");
  if (!saveButton) return;
  saveButton.addEventListener("click", async () => {
    const message = $("#profileSaveMessage");
    if (message) {
      message.textContent = "正在保存...";
      message.classList.remove("success", "error");
    }
    try {
      await apiFetch(API.profile, { method: "POST", body: JSON.stringify({ email: $("#profileEmail").value.trim(), notice: $("#profileNotice").value.trim() }) });
      if (message) {
        message.textContent = "已保存。";
        message.classList.add("success");
      }
      await reloadAll();
    } catch (error) {
      if (message) {
        message.textContent = error.message;
        message.classList.add("error");
      }
    }
  });
}

async function loadEditors() {
  const data = await apiFetch(API.editors);
  state.editors = data.items || [];
}

async function loadDashboard() {
  if (!state.currentUser) return;
  const data = await apiFetch(API.dashboard);
  state.dashboard = data;
}

async function loadSubmissions() {
  if (!state.currentUser) return;
  const data = await apiFetch(API.submissions);
  state.submissions = data.items || [];
}

async function loadMessages() {
  if (!state.currentUser) {
    state.messages = [];
    return;
  }
  const data = await apiFetch(API.messages);
  state.messages = data.items || [];
}

async function loadIps() {
  const query = new URLSearchParams({ page: String(state.pagination.page), pageSize: String(PAGE_SIZE) });
  if (state.filters.channel) query.set("channel", state.filters.channel);
  if (state.filters.rating2026) query.set("rating2026", state.filters.rating2026);
  if (state.filters.bookName) query.set("bookName", state.filters.bookName);
  const data = await apiFetch(`${API.ips}?${query.toString()}`);
  state.ips = data.items || [];
  state.pagination.total = data.total || 0;
  state.pagination.channels = data.channels || [];
  state.pagination.ratings = data.ratings || [];
}

async function loadCuratedIps() {
  const data = await apiFetch(API.curatedIps);
  state.curatedIps = data.items || [];
}

async function loadProfile() {
  if (!state.currentUser) {
    state.profileData = null;
    return;
  }
  const targetId = state.profileTarget?.id || state.currentUser.id;
  const data = await apiFetch(`${API.profile}?id=${encodeURIComponent(targetId)}`);
  state.profileData = data;
}

async function reloadAll() {
  if (state.currentUser) {
    await Promise.all([loadEditors(), loadIps(), loadCuratedIps(), loadSubmissions(), loadDashboard(), loadMessages(), loadProfile()]);
  } else {
    await Promise.all([loadEditors(), loadIps(), loadCuratedIps()]);
  }
  renderAll();
}

function renderAll() {
  renderNavigation();
  updateTopbar();
  renderIpImportPanel();
  renderIpTable();
  renderCuratedLibrary();
  renderSubmissions();
  renderBackend();
  renderAdmin();
  renderProfile();
  renderMessages();
}

async function handleLogin(event) {
  event.preventDefault();
  elements.loginMessage.textContent = "";
  try {
    let payload = {};
    if (state.loginMode === "admin") {
      payload = { role: "admin", password: elements.passwordInput.value.trim() };
    } else if (state.loginMode === "editor") {
      payload = { role: "editor", username: elements.usernameInput.value.trim(), password: elements.passwordInput.value.trim() };
    } else {
      payload = { role: "writer", penName: elements.penNameInput.value.trim(), email: elements.emailInput.value.trim(), password: elements.passwordInput.value.trim() };
    }
    const data = await apiFetch(API.login, { method: "POST", body: JSON.stringify(payload) });
    state.currentUser = data.user;
    elements.loginMessage.textContent = "登录成功。";
    elements.loginMessage.classList.add("success");
    closeLoginModal();
    await reloadAll();
    switchView(state.loginMode === "writer" ? "ip" : state.loginMode === "admin" ? "admin" : "editor");
  } catch (error) {
    elements.loginMessage.textContent = error.message;
  }
}

async function logout() {
  await apiFetch(API.logout, { method: "POST", body: "{}" });
  state.currentUser = null;
  state.messages = [];
  state.submissions = [];
  state.profileData = null;
  state.filters = { channel: "", rating2026: "", bookName: "" };
  state.pagination.page = 1;
  await reloadAll();
  switchView("home");
}

async function importIpRows() {
  if (!isEditorLike()) return;
  await uploadImportedRows({
    file: elements.ipFileInput.files[0],
    pastedText: elements.ipPasteArea.value,
    sourceLink: elements.feishuLink.value.trim(),
    targetMessage: elements.importMessage,
    kind: "main",
    endpoint: API.importIps,
  });
  elements.ipPasteArea.value = "";
  elements.ipFileInput.value = "";
  updateChosenFileName(elements.ipFileName, null);
}

async function importCuratedRows() {
  if (!isEditorLike()) return;
  if (!state.selectedCuratedEditorId) {
    setImportStatus(elements.curatedMessage, "请先选择一个编辑，再导入严选 IP。", "error");
    return;
  }
  await uploadImportedRows({
    file: elements.curatedFileInput.files[0],
    pastedText: elements.curatedPasteArea.value,
    sourceLink: elements.curatedSourceInput.value.trim(),
    targetMessage: elements.curatedMessage,
    kind: "curated",
    endpoint: API.importCurated,
    extraBody: { editorId: state.selectedCuratedEditorId },
  });
  elements.curatedFileInput.value = "";
  elements.curatedPasteArea.value = "";
  updateChosenFileName(elements.curatedFileName, null);
}

async function clearIpRows() {
  if (!isEditorLike()) return;
  if (!confirm("确定清空IP库吗？")) return;
  await apiFetch(API.clearIps, { method: "DELETE" });
  await reloadAll();
}

async function exportIpRows() {
  if (!isEditorLike()) return;
  const response = await fetch(API.exportIps, { credentials: "include" });
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "qimao-ip-export.csv";
  a.click();
  URL.revokeObjectURL(url);
}

async function claimIp(ipId) {
  await apiFetch(`${API.ips}/${ipId}/claim`, { method: "POST", body: "{}" });
  await reloadAll();
}

function openSubmissionFile(submission) {
  if (submission.fileUrl) {
    window.open(submission.fileUrl, "_blank", "noopener");
    return;
  }
  alert(`稿件：${submission.fileName}\n备注：${submission.note || "无"}\n\n该稿件暂无可打开的上传文件。`);
}

async function deleteIp(ipId) {
  if (!confirm("确定删除这条 IP 吗？")) return;
  await apiFetch(`${API.ips}/${ipId}`, { method: "DELETE" });
  await reloadAll();
}

function openUpload(ipId) {
  const ip = state.ips.find((item) => item.id === ipId);
  if (!ip) return;
  state.activeIpId = ipId;
  elements.uploadIpTitle.textContent = getIpTitle(ip);
  elements.scriptFileInput.value = "";
  elements.scriptNote.value = "";
  elements.uploadMessage.textContent = "";
  elements.uploadMessage.classList.remove("success");
  elements.uploadModal.classList.remove("hidden");
}

function closeUploadModal() {
  elements.uploadModal.classList.add("hidden");
}

async function uploadScript(event) {
  event.preventDefault();
  const file = elements.scriptFileInput.files[0];
  if (!file || !state.activeIpId) {
    elements.uploadMessage.textContent = "请选择需要上传的文档。";
    return;
  }
  try {
    const formData = new FormData();
    formData.append("ipId", state.activeIpId);
    formData.append("file", file);
    formData.append("note", elements.scriptNote.value.trim());
    await apiFetch(API.submissions, {
      method: "POST",
      body: formData,
    });
    elements.uploadMessage.textContent = "提交成功。";
    elements.uploadMessage.classList.add("success");
    await reloadAll();
  } catch (error) {
    elements.uploadMessage.textContent = error.message;
  }
}

const feedbackState = { submissionId: "", action: "" };

function openFeedback(submissionId, action) {
  const submission = state.submissions.find((item) => item.id === submissionId);
  if (!submission) return;
  const actionConfig = {
    reject: { title: "驳回稿件", submit: "确认驳回", needsReason: true },
    initialPass: { title: "初审通过", submit: "确认初审通过", needsReason: false },
    reviewReject: { title: "复审驳回", submit: "确认复审驳回", needsReason: true },
    signable: { title: "可签约确认", submit: "确认可签约", needsReason: false },
  }[action] || { title: "处理稿件", submit: "确认处理", needsReason: false };
  feedbackState.submissionId = submissionId;
  feedbackState.action = action;
  elements.feedbackReason.value = "";
  elements.feedbackMessage.textContent = "";
  elements.feedbackSubmissionTitle.textContent = `${submission.fileName} · ${submission.ipTitle}`;
  elements.feedbackTitle.textContent = actionConfig.title;
  elements.feedbackReason.parentElement.classList.toggle("hidden", !actionConfig.needsReason);
  elements.feedbackSubmit.textContent = actionConfig.submit;
  elements.feedbackModal.classList.remove("hidden");
}

function closeFeedbackModal() {
  elements.feedbackModal.classList.add("hidden");
}

async function submitFeedback(event) {
  event.preventDefault();
  try {
    await apiFetch(`${API.submissions}/${feedbackState.submissionId}/status`, {
      method: "POST",
      body: JSON.stringify({
        action: feedbackState.action,
        reason: elements.feedbackReason.value.trim(),
      }),
    });
    closeFeedbackModal();
    await reloadAll();
  } catch (error) {
    elements.feedbackMessage.textContent = error.message;
  }
}

function openMessages() {
  elements.messageModal.classList.remove("hidden");
}

function closeMessages() {
  elements.messageModal.classList.add("hidden");
  apiFetch(API.messagesRead, { method: "POST", body: "{}" }).catch(() => {});
  reloadAll().catch(() => {});
}

function getRoleText(role) {
  return { admin: "管理员", editor: "编辑", writer: "编剧" }[role] || "成员";
}

function renderCollaborationComments() {
  const comments = state.collaboration.comments || [];
  elements.collaborationList.innerHTML = comments.length
    ? comments.map((comment) => `
      <article class="collaboration-item">
        <div>
          <strong>${escapeHtml(comment.author?.username || "系统")}</strong>
          <span>${escapeHtml(getRoleText(comment.author?.role))} · ${escapeHtml(comment.createdAt || "")}</span>
        </div>
        <p>${escapeHtml(cleanCellText(comment.body))}</p>
      </article>
    `).join("")
    : '<div class="empty-state compact">暂无协作留言。</div>';
}

async function openCollaboration(ipId) {
  const ip = state.ips.find((item) => item.id === ipId) || state.curatedIps.find((item) => item.id === ipId);
  state.collaboration = { ipId, ipTitle: getIpTitle(ip), comments: [] };
  elements.collaborationTitle.textContent = "协作留言";
  elements.collaborationIpTitle.textContent = getIpTitle(ip);
  elements.collaborationBody.value = "";
  elements.collaborationMessage.textContent = "正在加载...";
  elements.collaborationMessage.classList.remove("success", "error");
  elements.collaborationModal.classList.remove("hidden");
  renderCollaborationComments();
  try {
    const data = await apiFetch(API.ipComments(ipId));
    state.collaboration.ipTitle = data.ip?.title || getIpTitle(ip);
    state.collaboration.comments = data.items || [];
    elements.collaborationIpTitle.textContent = state.collaboration.ipTitle;
    elements.collaborationMessage.textContent = "";
    renderCollaborationComments();
  } catch (error) {
    elements.collaborationMessage.textContent = error.message;
    elements.collaborationMessage.classList.add("error");
  }
}

function closeCollaboration() {
  elements.collaborationModal.classList.add("hidden");
}

async function submitCollaboration(event) {
  event.preventDefault();
  const body = elements.collaborationBody.value.trim();
  if (!body) {
    elements.collaborationMessage.textContent = "请输入协作留言内容。";
    elements.collaborationMessage.classList.add("error");
    return;
  }
  elements.collaborationMessage.textContent = "正在发送...";
  elements.collaborationMessage.classList.remove("success", "error");
  try {
    await apiFetch(API.ipComments(state.collaboration.ipId), {
      method: "POST",
      body: JSON.stringify({ body }),
    });
    elements.collaborationBody.value = "";
    const data = await apiFetch(API.ipComments(state.collaboration.ipId));
    state.collaboration.comments = data.items || [];
    elements.collaborationMessage.textContent = "已发送。";
    elements.collaborationMessage.classList.add("success");
    renderCollaborationComments();
    await loadMessages();
    updateTopbar();
  } catch (error) {
    elements.collaborationMessage.textContent = error.message;
    elements.collaborationMessage.classList.add("error");
  }
}

async function applyFilters() {
  await loadIps();
  renderIpTable();
}

function updateFilter(filterKey, value) {
  state.filters = { ...state.filters, [filterKey]: value };
  state.pagination.page = 1;
  if (filterTimer) clearTimeout(filterTimer);
  filterTimer = setTimeout(() => {
    applyFilters().catch((error) => {
      elements.filterMessage.textContent = error.message || "筛选失败。";
      elements.filterMessage.classList.add("error");
    });
  }, filterKey === "bookName" ? 300 : 0);
}

async function resetFilters() {
  state.filters = { channel: "", rating2026: "", bookName: "" };
  state.pagination.page = 1;
  if (filterTimer) clearTimeout(filterTimer);
  await loadIps();
  renderIpTable();
}

async function addEditor(event) {
  event.preventDefault();
  if (!state.currentUser || state.currentUser.role !== "admin") return;
  try {
    await apiFetch(API.adminUsers, {
      method: "POST",
      body: JSON.stringify({
        role: "editor",
        username: elements.editorName.value.trim(),
        email: elements.editorEmail.value.trim(),
        password: elements.editorPassword.value.trim(),
      }),
    });
    elements.editorForm.reset();
    await reloadAll();
  } catch (error) {
    alert(error.message);
  }
}

async function startup() {
  try {
    await refreshMe();
  } catch {
    state.currentUser = null;
  }
  await reloadAll();
  switchView("home");
}

elements.navButtons.forEach((button) => {
  button.addEventListener("click", () => {
    if (button.dataset.view === "profile") state.profileTarget = null;
    if (button.id === "ipNavToggle") {
      elements.ipSubnav.classList.toggle("open");
      switchView("ip");
      return;
    }
    switchView(button.dataset.view);
  });
});

elements.ipFileInput.addEventListener("change", () => updateChosenFileName(elements.ipFileName, elements.ipFileInput.files[0]));
elements.curatedFileInput.addEventListener("change", () => updateChosenFileName(elements.curatedFileName, elements.curatedFileInput.files[0]));
elements.subnavButtons.forEach((button) => button.addEventListener("click", () => switchView(button.dataset.view)));
elements.entryButtons.forEach((button) => button.addEventListener("click", () => openLogin(button.dataset.role)));
elements.homeScrollButtons.forEach((button) => {
  button.addEventListener("click", () => {
    const target = document.getElementById(button.dataset.scrollTarget);
    if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
  });
});
elements.logoutButton.addEventListener("click", logout);
elements.userBadge.addEventListener("click", () => {
  state.profileTarget = null;
  switchView("profile");
});
elements.messageButton.addEventListener("click", openMessages);
elements.closeLogin.addEventListener("click", closeLoginModal);
elements.loginModal.addEventListener("click", (event) => {
  if (event.target === elements.loginModal) closeLoginModal();
});
elements.loginForm.addEventListener("submit", handleLogin);
elements.writerRegisterButton.addEventListener("click", async () => {
  elements.loginMessage.textContent = "";
  try {
    const data = await apiFetch(API.registerWriter, {
      method: "POST",
      body: JSON.stringify({
        penName: elements.penNameInput.value.trim(),
        email: elements.emailInput.value.trim(),
        password: elements.passwordInput.value.trim(),
      }),
    });
    state.currentUser = data.user;
    closeLoginModal();
    await reloadAll();
    switchView("ip");
  } catch (error) {
    elements.loginMessage.textContent = error.message;
  }
});
elements.importIpButton.addEventListener("click", importIpRows);
elements.importIpFileButton.addEventListener("click", importIpRows);
elements.importIpPasteButton.addEventListener("click", importIpRows);
elements.importIpLinkButton.addEventListener("click", async () => {
  if (!isEditorLike()) return;
  setImportStatus(elements.importMessage, "正在拉取链接内容，请稍候...");
  try {
    const result = await apiFetch("/api/import/link", {
      method: "POST",
      body: JSON.stringify({
        link: elements.feishuLink.value.trim(),
        libraryType: "main",
      }),
    });
    setImportStatus(elements.importMessage, `已导入 ${result.count || 0} 条数据。`, "success");
    await reloadAll();
  } catch (error) {
    setImportStatus(elements.importMessage, error.message, "error");
  }
});
elements.exportIpButton.addEventListener("click", exportIpRows);
elements.clearIpButton.addEventListener("click", clearIpRows);
elements.importCuratedButton.addEventListener("click", importCuratedRows);
elements.importCuratedFileButton.addEventListener("click", importCuratedRows);
elements.importCuratedPasteButton.addEventListener("click", importCuratedRows);
elements.channelFilter.addEventListener("change", () => updateFilter("channel", elements.channelFilter.value));
elements.ratingFilter.addEventListener("change", () => updateFilter("rating2026", elements.ratingFilter.value));
elements.bookSearchInput.addEventListener("input", () => updateFilter("bookName", elements.bookSearchInput.value.trim()));
elements.resetFilterButton.addEventListener("click", resetFilters);
elements.editorForm.addEventListener("submit", addEditor);
elements.closeUpload.addEventListener("click", closeUploadModal);
elements.uploadModal.addEventListener("click", (event) => {
  if (event.target === elements.uploadModal) closeUploadModal();
});
elements.scriptUploadForm.addEventListener("submit", uploadScript);
elements.closeFeedback.addEventListener("click", closeFeedbackModal);
elements.feedbackModal.addEventListener("click", (event) => {
  if (event.target === elements.feedbackModal) closeFeedbackModal();
});
elements.feedbackForm.addEventListener("submit", submitFeedback);
elements.closeMessages.addEventListener("click", closeMessages);
elements.messageModal.addEventListener("click", (event) => {
  if (event.target === elements.messageModal) closeMessages();
});
elements.closeCollaboration.addEventListener("click", closeCollaboration);
elements.collaborationModal.addEventListener("click", (event) => {
  if (event.target === elements.collaborationModal) closeCollaboration();
});
elements.collaborationForm.addEventListener("submit", submitCollaboration);

window.addEventListener("hashchange", () => {
  const view = location.hash.replace("#", "") || "home";
  switchView(view);
});

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", startup, { once: true });
} else {
  startup();
}
