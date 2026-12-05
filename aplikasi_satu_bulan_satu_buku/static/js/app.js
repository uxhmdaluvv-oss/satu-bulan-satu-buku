// Konfirmasi hapus/kirim, filter otomatis, tampil-sembunyi sandi, bintang rating.
document.addEventListener("submit", function (e) {
  var f = e.target, msg = f.getAttribute("data-confirm");
  var btn = e.submitter && e.submitter.getAttribute("data-confirm");
  if ((msg || btn) && !window.confirm(btn || msg)) e.preventDefault();
});
document.querySelectorAll("select[data-auto]").forEach(function (s) {
  s.addEventListener("change", function () { s.form.submit(); });
});
document.querySelectorAll("[data-toggle-pw]").forEach(function (b) {
  b.addEventListener("click", function () {
    var i = b.parentNode.querySelector("input");
    i.type = i.type === "password" ? "text" : "password";
  });
});
document.querySelectorAll(".tabs input[type=radio]").forEach(function (r) {
  r.addEventListener("change", function () { window.location = "?role=" + r.value; });
});
var rt = document.getElementById("rating");
if (rt) {
  var labels = JSON.parse(rt.dataset.labels), out = document.getElementById("rating-label");
  rt.querySelectorAll("input").forEach(function (i) {
    i.addEventListener("change", function () { out.textContent = labels[i.value]; });
  });
}
