// Catálogo VAHO: lee data/catalogo.json (generado desde la planilla) y arma la página.
const PERFILES = {
  fresco: ["fresco", "cítrico", "marino", "herbal", "verde", "ligero", "limpio", "jengibre"],
  dulce: ["dulce", "vainilla", "caramelo", "cacao", "miel", "cremoso", "canela"],
  amaderado: ["amaderado", "especiado", "cálido", "tabaco", "intenso", "seco"],
  frutal: ["frutal", "tropical", "coco", "higo", "floral", "rosas"],
};
const estado = { genero: "", perfil: "" };
let config = {};
let datos = { decants: [], botellas: [] };

const pesos = (n) => "$" + n.toLocaleString("es-AR");
const el = (tag, clase, texto) => {
  const n = document.createElement(tag);
  if (clase) n.className = clase;
  if (texto !== undefined) n.textContent = texto;
  return n;
};

function linkWhatsApp(mensaje) {
  if (config.whatsapp_numero) {
    return `https://wa.me/${config.whatsapp_numero}?text=${encodeURIComponent(mensaje)}`;
  }
  return config.whatsapp_link;
}

function perfilesDe(notas) {
  const n = notas.toLowerCase();
  return Object.keys(PERFILES).filter((p) => PERFILES[p].some((palabra) => n.includes(palabra)));
}

function tarjeta(d) {
  const t = el("article", "tarjeta" + (d.stock ? "" : " agotado"));
  const foto = el("div", "foto");
  if (d.foto) {
    const img = el("img");
    img.src = d.foto;
    img.alt = `Frasco de ${d.marca} ${d.perfume}`;
    img.loading = "lazy";
    img.width = 375;
    img.height = 500;
    foto.append(img);
  } else {
    const placa = el("div", "placa");
    placa.append(el("span", "", "VAHO"), el("small", "", d.perfume));
    foto.append(placa);
  }
  const info = el("div", "info");
  if (!d.stock) info.append(el("span", "etiqueta", "Sin stock"));
  info.append(el("span", "marca-p", d.marca), el("h3", "", d.perfume), el("p", "notas", d.notas));
  const precios = el("div", "precios");
  const p5 = el("span", "", "5 ml ");
  p5.append(el("b", "", pesos(d.p5)));
  precios.append(p5);
  if (d.p10) {
    const p10 = el("span", "", "10 ml ");
    p10.append(el("b", "", pesos(d.p10)));
    precios.append(p10);
  }
  const pedir = el("a", "pedir", d.stock ? "Pedir" : "Sin stock");
  pedir.href = linkWhatsApp(`Hola! Quiero el decant de ${d.marca} ${d.perfume}.`);
  pedir.target = "_blank";
  pedir.rel = "noopener";
  info.append(precios, pedir);
  t.append(foto, info);
  return t;
}

function pintarDecants() {
  const grilla = document.getElementById("grilla-decants");
  const lista = datos.decants
    .filter((d) => !estado.genero || d.genero === estado.genero || d.genero === "Unisex")
    .filter((d) => !estado.perfil || perfilesDe(d.notas).includes(estado.perfil))
    .sort((a, b) => (b.stock - a.stock) || (!!b.foto - !!a.foto));
  grilla.replaceChildren(...lista.map(tarjeta));
  if (!lista.length) grilla.append(el("p", "vacio", "No hay decants con ese filtro."));
}

function pintarBotellas() {
  const q = document.getElementById("buscar").value.trim().toLowerCase();
  const g = document.getElementById("f-genero").value;
  const s = document.getElementById("f-segmento").value;
  const filtradas = datos.botellas.filter((b) =>
    (!q || `${b.marca} ${b.perfume}`.toLowerCase().includes(q)) &&
    (!g || b.genero === g || b.genero === "Unisex") &&
    (!s || b.segmento === s));
  const porMarca = new Map();
  filtradas.forEach((b) => {
    if (!porMarca.has(b.marca)) porMarca.set(b.marca, []);
    porMarca.get(b.marca).push(b);
  });
  const contenedor = document.getElementById("lista-botellas");
  const grupos = [...porMarca.entries()].map(([marca, items]) => {
    const grupo = el("div", "grupo");
    grupo.append(el("h3", "", marca));
    items.forEach((b) => {
      const a = el("a", "item");
      a.href = linkWhatsApp(`Hola! Quiero encargar ${b.marca} ${b.perfume}.`);
      a.target = "_blank";
      a.rel = "noopener";
      a.append(el("span", "nombre", b.perfume), el("span", "puntos"), el("span", "valor", pesos(b.precio)));
      grupo.append(a);
    });
    return grupo;
  });
  contenedor.replaceChildren(...grupos);
  document.getElementById("sin-resultados").hidden = filtradas.length > 0;
}

function conectarFiltros() {
  document.querySelectorAll(".chips").forEach((grupo) => {
    grupo.addEventListener("click", (e) => {
      const boton = e.target.closest("button");
      if (!boton) return;
      grupo.querySelectorAll("button").forEach((b) => b.classList.toggle("activo", b === boton));
      estado[grupo.dataset.filtro] = boton.dataset.valor;
      pintarDecants();
    });
  });
  ["buscar", "f-genero", "f-segmento"].forEach((id) =>
    document.getElementById(id).addEventListener("input", pintarBotellas));
}

async function iniciar() {
  const [c, d] = await Promise.all([
    fetch("config.json").then((r) => r.json()),
    fetch("data/catalogo.json", { cache: "no-cache" }).then((r) => r.json()),
  ]);
  config = c;
  datos = d;
  document.getElementById("fecha").textContent = d.actualizado;
  document.getElementById("wa-general").href = linkWhatsApp("Hola! Quiero hacer una consulta.");
  conectarFiltros();
  pintarDecants();
  pintarBotellas();
  document.body.dataset.listo = "1"; // señal para generar el PDF
}

iniciar();
