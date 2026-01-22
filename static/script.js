const toggleBtn = document.getElementById("dark-mode-toggle");

// Check for saved theme in localStorage on load
const savedTheme = localStorage.getItem("theme") || "light";
document.documentElement.setAttribute("data-theme", savedTheme);

toggleBtn.addEventListener("click", () => {
  const currentTheme = document.documentElement.getAttribute("data-theme");
  const targetTheme = currentTheme === "dark" ? "light" : "dark";
  
  document.documentElement.setAttribute("data-theme", targetTheme);
  
  // Save preference for next visit
  localStorage.setItem("theme", targetTheme);
});