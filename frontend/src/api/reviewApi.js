import axios from "axios";

export const API = import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? "http://localhost:5000" : "https://ai-engineering-reviewer.onrender.com");

export async function runReview(code) {
  const response = await axios.post(
    `${API}/review`,
    {
      code,
    }
  );

  return response.data;
}

export async function generateRefactor(code) {
  const response = await axios.post(
    `${API}/refactor`,
    {
      code,
    }
  );

  return response.data;
}

export async function getHistory() {
  const response = await axios.get(
    `${API}/history`
  );

  return response.data;
}
export async function downloadReport(format, report) {
  const response = await axios.post(`${API}/export/${format}`, report, { responseType: "blob" });
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = `engineering-report.${format === "markdown" ? "md" : format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
