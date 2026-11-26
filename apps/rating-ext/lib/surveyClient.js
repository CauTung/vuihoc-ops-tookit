const SURVEY_ORIGIN = 'https://survey.vuihoc.vn';
const GRAPHQL_ENDPOINT = 'https://survey-api.vuihoc.vn/graphql';
const DEFAULT_PAGE_SIZE = 500;

const SURVEY_LESSONS_QUERY = `query SurveyLessons($where: Object, $limit: Int, $order: Object, $page: Int) {
  surveyLessons(where: $where, limit: $limit, order: $order, page: $page) {
    id
    classinLessonId
    lessonName
    classId
    className
    subjectName
    ratingCount
    ratingAverage
    lessonId
    sourceName
    gradeId
    lessonStartTime
    studentRating
  }
  surveyLessonsAggregate(where: $where) {
    count
  }
}`;

/**
 * Read `access_token` from localStorage of the active survey.vuihoc.vn tab.
 * Never logs or persists the token.
 * @returns {Promise<string>}
 */
async function readAccessTokenFromActiveTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !tab.id || !tab.url || !tab.url.startsWith(SURVEY_ORIGIN)) {
    throw new Error(
      'Tab hiện tại không phải trang survey.vuihoc.vn. Hãy mở tab survey.vuihoc.vn đã đăng nhập rồi thử lại.'
    );
  }

  let results;
  try {
    results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => window.localStorage.getItem('access_token'),
    });
  } catch (err) {
    throw new Error(
      `Không thể đọc phiên đăng nhập từ tab survey.vuihoc.vn (${err?.message || 'lỗi scripting'}).`
    );
  }

  const token = results?.[0]?.result;
  if (!token || typeof token !== 'string') {
    throw new Error(
      'Không tìm thấy access_token trên trang survey.vuihoc.vn. Hãy tải lại trang hoặc đăng nhập lại.'
    );
  }

  return token;
}

/**
 * Execute a single read-only SurveyLessons GraphQL page request.
 * @param {string} token
 * @param {object} variables
 */
async function fetchLessonsPage(token, variables) {
  let response;
  try {
    response = await fetch(GRAPHQL_ENDPOINT, {
      method: 'POST',
      credentials: 'omit',
      headers: {
        authorization: `Bearer ${token}`,
        'content-type': 'application/json',
        'apollo-require-preflight': 'true',
        'x-apollo-operation-name': 'true',
      },
      body: JSON.stringify({
        operationName: 'SurveyLessons',
        query: SURVEY_LESSONS_QUERY,
        variables,
      }),
    });
  } catch (err) {
    throw new Error(`Lỗi mạng khi gọi survey-api.vuihoc.vn: ${err?.message || 'không xác định'}`);
  }

  if (response.status === 401) {
    throw new Error('Token hết hạn, hãy tải lại trang survey hoặc đăng nhập lại');
  }

  if (!response.ok) {
    throw new Error(`Lỗi HTTP ${response.status} từ survey-api.vuihoc.vn.`);
  }

  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new Error('Phản hồi từ survey-api.vuihoc.vn không phải JSON hợp lệ.');
  }

  if (Array.isArray(payload?.errors) && payload.errors.length > 0) {
    const firstMsg = payload.errors[0]?.message || 'Lỗi không xác định';
    throw new Error(`GraphQL trả về lỗi: ${firstMsg}`);
  }

  const rows = payload?.data?.surveyLessons;
  const totalCount = payload?.data?.surveyLessonsAggregate?.count;
  if (!Array.isArray(rows)) {
    throw new Error('Dữ liệu surveyLessons trả về không đúng định dạng.');
  }

  return {
    rows,
    totalCount: typeof totalCount === 'number' ? totalCount : rows.length,
  };
}

/**
 * Fetch all lessons across [minIsoDate, maxIsoDate] (YYYY-MM-DD) with 1-based pagination
 * and deduplication by `id`.
 * @param {string} minIsoDate
 * @param {string} maxIsoDate
 * @param {number} [limit=500]
 * @returns {Promise<{ lessons: Array<object>, totalCount: number }>}
 */
export async function fetchLessonsByDateRange(
  minIsoDate,
  maxIsoDate,
  limit = DEFAULT_PAGE_SIZE
) {
  const token = await readAccessTokenFromActiveTab();

  const where = {
    lessonStartTime: {
      $gte: `${minIsoDate} 00:00`,
      $lte: `${maxIsoDate} 23:59`,
    },
  };
  const order = [
    ['lessonStartTime', 'desc'],
    ['lessonId', 'asc'],
  ];

  const byId = new Map();
  const extraNoId = [];
  let page = 1;
  let totalCount = 0;

  while (true) {
    const res = await fetchLessonsPage(token, { where, page, limit, order });
    totalCount = res.totalCount;

    for (const row of res.rows) {
      if (row.id !== null && row.id !== undefined) {
        const key = String(row.id);
        if (!byId.has(key)) byId.set(key, row);
      } else {
        extraNoId.push(row);
      }
    }

    const collected = byId.size + extraNoId.length;
    if (res.rows.length === 0 || collected >= totalCount || res.rows.length < limit) {
      break;
    }
    page += 1;
  }

  return {
    lessons: [...byId.values(), ...extraNoId],
    totalCount,
  };
}
