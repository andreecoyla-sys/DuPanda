// ============================================================
// CONFIGURACIÓN GENERAL DE LA TIENDA DU PANDA
// ============================================================
const WHATSAPP_NUMBER = "51974379966"; // Número oficial de Du Panda
const TARIFA_DELIVERY = 10;            // S/ 10 delivery local (0 = GRATIS)
const TARIFA_PROVINCIA = 15;           // S/ 15 envío a provincia

// Perfumes cargados directamente desde la base de datos de Django
const PERFUMES_DATA = window.DJANGO_PERFUMES || [];

// ============================================================
// ESTADO DE LA APLICACIÓN
// ============================================================
let activeCategory = "ALL";
let activeSize = "ALL";
let searchQuery = "";
let sortOption = "featured";
let showOnlyFavorites = false;

let favorites = JSON.parse(localStorage.getItem("dupanda-favs") || "[]");
let cart = JSON.parse(localStorage.getItem("dupanda-cart") || "[]");

let currentModalPerfume = null;
let selectedVariantIndex = 0;
let modalQty = 1;

// Estado del visor fullscreen con zoom
let fsZoom = 1;
let fsPanX = 0;
let fsPanY = 0;
let isDraggingFs = false;
let dragStartX = 0;
let dragStartY = 0;

// ============================================================
// ELEMENTOS DEL DOM
// ============================================================
const productGrid = document.getElementById("product-grid");
const productCount = document.getElementById("product-count");
const collectionTitle = document.getElementById("collection-title");
const emptyState = document.getElementById("empty-state");
const searchInput = document.getElementById("search-input");
const sortSelect = document.getElementById("sort-select");

const favBadge = document.getElementById("fav-badge");
const cartBadge = document.getElementById("cart-badge");

// ============================================================
// UTILIDADES DE FORMATO Y PERSISTENCIA
// ============================================================
function formatPEN(amount) {
    return "S/ " + Number(amount).toFixed(2);
}

function saveFavorites() {
    localStorage.setItem("dupanda-favs", JSON.stringify(favorites));
    updateHeaderBadges();
}

function saveCart() {
    localStorage.setItem("dupanda-cart", JSON.stringify(cart));
    updateHeaderBadges();
}

function updateHeaderBadges() {
    if (favorites.length > 0) {
        favBadge.textContent = favorites.length;
        favBadge.classList.remove("hidden");
    } else {
        favBadge.classList.add("hidden");
    }

    const totalItems = cart.reduce((acc, item) => acc + item.qty, 0);
    if (totalItems > 0) {
        cartBadge.textContent = totalItems;
        cartBadge.classList.remove("hidden");
    } else {
        cartBadge.classList.add("hidden");
    }
}

// ============================================================
// RENDERIZADO DE TARJETAS LIMPIAS (SIN ELEMENTOS SOBRE EL FRASCO)
// ============================================================
function getFilteredPerfumes() {
    let list = [...PERFUMES_DATA];

    if (showOnlyFavorites) {
        list = list.filter(p => favorites.includes(p.id));
    } else if (activeCategory !== "ALL") {
        if (activeCategory === "DECANTS") {
            list = list.filter(p => p.variants.some(v => v.short !== "FRASCO"));
        } else {
            list = list.filter(p => p.gender === activeCategory);
        }
    }

    if (activeSize !== "ALL") {
        list = list.filter(p => p.variants.some(v => v.short === activeSize));
    }

    if (searchQuery.trim() !== "") {
        const q = searchQuery.toLowerCase();
        list = list.filter(p =>
            p.name.toLowerCase().includes(q) ||
            p.brand.toLowerCase().includes(q) ||
            p.notes.top.toLowerCase().includes(q) ||
            p.notes.heart.toLowerCase().includes(q) ||
            p.notes.base.toLowerCase().includes(q)
        );
    }

    if (sortOption === "price-asc") {
        list.sort((a, b) => a.variants[0].price - b.variants[0].price);
    } else if (sortOption === "price-desc") {
        list.sort((a, b) => b.variants[0].price - a.variants[0].price);
    }

    return list;
}

function renderCatalog() {
    const items = getFilteredPerfumes();
    productCount.textContent = `${items.length} ${items.length === 1 ? "fragancia disponible" : "fragancias disponibles"}`;

    if (items.length === 0) {
        productGrid.innerHTML = "";
        emptyState.classList.remove("hidden");
        return;
    }

    emptyState.classList.add("hidden");

    productGrid.innerHTML = items.map(perfume => {
        const isFav = favorites.includes(perfume.id);
        const activeVar = activeSize !== "ALL"
            ? (perfume.variants.find(v => v.short === activeSize) || perfume.variants[0])
            : (activeCategory === "DECANTS"
                ? (perfume.variants.find(v => v.short === "10 ML") || perfume.variants[0])
                : perfume.variants[0]);

        return `
        <article class="group bg-white dark:bg-[#151210] border border-[#E6DFD3] dark:border-[#26211D] rounded-2xl overflow-hidden flex flex-col justify-between transition-all duration-300 hover:border-[#B89146] hover:shadow-lg">
            <!-- Franja superior separada: Insignia + Favorito -->
            <div class="px-3.5 pt-3 pb-1.5 flex items-center justify-between gap-2">
                <span class="text-[9px] font-extrabold tracking-[0.16em] uppercase px-2.5 py-1 rounded-full bg-[#FAF7F2] dark:bg-[#221D19] text-[#B89146] border border-[#E6DFD3] dark:border-[#332C26]">
                    ${perfume.badge}
                </span>
                <button type="button" onclick="toggleFavorite(event, ${perfume.id})" aria-label="Guardar en favoritos"
                        class="w-7 h-7 rounded-full flex items-center justify-center text-neutral-400 hover:text-[#B89146] transition-colors cursor-pointer">
                    <svg class="w-4 h-4 ${isFav ? "fill-[#B89146] text-[#B89146]" : "fill-none"}" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" d="M21 8.25c0-2.485-2.099-4.5-4.688-4.5-1.935 0-3.597 1.126-4.312 2.733-.715-1.607-2.377-2.733-4.313-2.733C5.1 3.75 3 5.765 3 8.25c0 7.22 9 12 9 12s9-4.78 9-12z"/>
                    </svg>
                </button>
            </div>

            <!-- Imagen completamente limpia y despejada -->
            <div onclick="openPerfumeModal(${perfume.id})"
                 class="bg-[#F3EFE8]/70 dark:bg-[#1B1714] mx-3 rounded-xl aspect-[4/4.3] flex items-center justify-center p-4 cursor-pointer overflow-hidden">
                <img src="${perfume.image}" alt="${perfume.name}" loading="lazy" class="perfume-card-img w-full h-full object-contain">
            </div>

            <!-- Información inferior -->
            <div onclick="openPerfumeModal(${perfume.id})" class="p-4 pt-3.5 cursor-pointer flex-1 flex flex-col justify-between">
                <div>
                    <div class="flex items-center justify-between text-[10px] font-bold tracking-wider uppercase text-neutral-400">
                        <span>${perfume.brand}</span>
                        <span>${perfume.stock} DISP.</span>
                    </div>
                    <h3 class="font-serif text-lg sm:text-[19px] font-bold leading-snug text-[#171412] dark:text-[#F5F1EB] mt-0.5 group-hover:text-[#B89146] transition-colors">
                        ${perfume.name}
                    </h3>
                    <p class="text-[11px] text-neutral-500 dark:text-neutral-400 line-clamp-1 mt-1">
                        ${perfume.notes.top}
                    </p>
                </div>

                <div class="mt-3 pt-2.5 border-t border-[#F0EAE0] dark:border-[#241F1B] flex items-center justify-between gap-2">
                    <div class="flex items-baseline gap-1.5">
                        <span class="text-sm font-extrabold text-[#171412] dark:text-white">${formatPEN(activeVar.price)}</span>
                        ${activeVar.oldPrice ? `<span class="text-[11px] text-neutral-400 line-through">${formatPEN(activeVar.oldPrice)}</span>` : ""}
                    </div>
                    <span class="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-[#FAF7F2] dark:bg-[#221D19] text-[#B89146]">
                        ${activeVar.short}
                    </span>
                </div>
            </div>
        </article>
        `;
    }).join("");
}

window.toggleFavorite = function(event, id) {
    event.stopPropagation();
    if (favorites.includes(id)) {
        favorites = favorites.filter(f => f !== id);
    } else {
        favorites.push(id);
    }
    saveFavorites();
    renderCatalog();
};

// ============================================================
// MODAL DE PERFUME CON PRECIO DINÁMICO POR PRESENTACIÓN
// ============================================================
window.openPerfumeModal = function(id) {
    const perfume = PERFUMES_DATA.find(p => p.id === id);
    if (!perfume) return;

    currentModalPerfume = perfume;
    modalQty = 1;

    const preIdx = activeSize !== "ALL"
        ? perfume.variants.findIndex(v => v.short === activeSize)
        : (activeCategory === "DECANTS" ? perfume.variants.findIndex(v => v.short === "10 ML") : 0);
    selectedVariantIndex = preIdx >= 0 ? preIdx : 0;

    document.getElementById("modal-img").src = perfume.image;
    document.getElementById("modal-img").alt = perfume.name;
    document.getElementById("modal-brand").textContent = perfume.brand;
    document.getElementById("modal-gender").textContent = perfume.gender;
    document.getElementById("modal-name").textContent = perfume.name;
    document.getElementById("modal-desc").textContent = perfume.description;
    document.getElementById("modal-note-top").textContent = perfume.notes.top;
    document.getElementById("modal-note-heart").textContent = perfume.notes.heart;
    document.getElementById("modal-note-base").textContent = perfume.notes.base;
    document.getElementById("modal-qty-val").textContent = modalQty;

    updateModalVariantUI();

    document.getElementById("product-modal").classList.remove("hidden");
    document.body.style.overflow = "hidden";
};

function updateModalVariantUI() {
    if (!currentModalPerfume) return;
    const variant = currentModalPerfume.variants[selectedVariantIndex];

    document.getElementById("modal-price").textContent = formatPEN(variant.price);
    document.getElementById("modal-selected-label").textContent = `(${variant.label})`;

    const oldEl = document.getElementById("modal-old-price");
    if (variant.oldPrice) {
        oldEl.textContent = formatPEN(variant.oldPrice);
        oldEl.classList.remove("hidden");
    } else {
        oldEl.classList.add("hidden");
    }

    const container = document.getElementById("modal-variants");
    const indexedVariants = currentModalPerfume.variants.map((v, idx) => ({ ...v, idx }));
    const frascos = indexedVariants.filter(v => v.short === "FRASCO");
    const decants = indexedVariants.filter(v => v.short !== "FRASCO");

    let html = "";

    if (frascos.length > 0) {
        html += frascos.map(v => {
            const active = v.idx === selectedVariantIndex;
            return `
            <button type="button" onclick="selectModalVariant(${v.idx})"
                    class="w-full p-3.5 rounded-xl border text-left flex items-center justify-between gap-3 transition-all cursor-pointer ${
                        active
                            ? "border-[#B89146] bg-[#FAF7F2] dark:bg-[#221D19] ring-1 ring-[#B89146]"
                            : "border-[#E6DFD3] dark:border-[#2E2823] hover:border-[#B89146]"
                    }">
                <div>
                    <div class="flex flex-wrap items-center gap-2">
                        <span class="text-sm font-bold text-[#171412] dark:text-white">${v.label}</span>
                        <span class="text-[9px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-[#F3EFE8] dark:bg-[#2A241F] text-[#8C7A6B] dark:text-[#D4B06A]">
                            Frasco original sellado
                        </span>
                    </div>
                    <span class="block text-xs font-bold text-[#B89146] mt-1">${formatPEN(v.price)}</span>
                </div>
                <span class="w-5 h-5 rounded-full flex items-center justify-center shrink-0 transition-colors ${
                    active
                        ? "bg-[#B89146] text-white"
                        : "border border-[#D8CEBE] dark:border-[#332C26]"
                }">
                    ${active ? `<svg class="w-3 h-3" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7"/></svg>` : ""}
                </span>
            </button>
            `;
        }).join("");
    }

    if (decants.length > 0) {
        html += `
        <div class="pt-1">
            <span class="block text-[11px] font-medium text-neutral-500 dark:text-neutral-400 text-center mb-2">
                O elige presentación en Decant:
            </span>
            <div class="grid grid-cols-3 gap-2">
                ${decants.map(v => {
                    const active = v.idx === selectedVariantIndex;
                    return `
                    <button type="button" onclick="selectModalVariant(${v.idx})"
                            class="p-2.5 rounded-xl border text-center transition-all cursor-pointer ${
                                active
                                    ? "border-[#B89146] bg-[#FAF7F2] dark:bg-[#221D19] ring-1 ring-[#B89146]"
                                    : "border-[#E6DFD3] dark:border-[#2E2823] hover:border-[#B89146]"
                            }">
                        <span class="block text-xs font-bold text-[#171412] dark:text-white">${v.label}</span>
                        <span class="block text-[11px] font-semibold text-[#B89146] mt-0.5">${formatPEN(v.price)}</span>
                    </button>
                    `;
                }).join("")}
            </div>
        </div>
        `;
    }

    container.innerHTML = html;
}

window.selectModalVariant = function(idx) {
    selectedVariantIndex = idx;
    updateModalVariantUI();
};

function closePerfumeModal() {
    document.getElementById("product-modal").classList.add("hidden");
    document.body.style.overflow = "";
}

document.getElementById("close-modal-btn").addEventListener("click", closePerfumeModal);
document.getElementById("product-modal").addEventListener("click", (e) => {
    if (e.target.id === "product-modal") closePerfumeModal();
});

document.getElementById("modal-qty-minus").addEventListener("click", () => {
    if (modalQty > 1) {
        modalQty--;
        document.getElementById("modal-qty-val").textContent = modalQty;
    }
});

document.getElementById("modal-qty-plus").addEventListener("click", () => {
    modalQty++;
    document.getElementById("modal-qty-val").textContent = modalQty;
});

document.getElementById("modal-add-cart-btn").addEventListener("click", () => {
    if (!currentModalPerfume) return;
    const variant = currentModalPerfume.variants[selectedVariantIndex];
    const key = `${currentModalPerfume.id}-${variant.short}`;

    const existing = cart.find(item => item.key === key);
    if (existing) {
        existing.qty += modalQty;
    } else {
        cart.push({
            key,
            id: currentModalPerfume.id,
            brand: currentModalPerfume.brand,
            name: currentModalPerfume.name,
            variantLabel: variant.label,
            price: variant.price,
            image: currentModalPerfume.image,
            qty: modalQty
        });
    }

    saveCart();
    closePerfumeModal();
    openCartDrawer();
});

// ============================================================
// VISOR A PANTALLA COMPLETA CON ZOOM (HASTA 400%)
// ============================================================
const fsViewer = document.getElementById("fullscreen-viewer");
const fsImg = document.getElementById("fs-img");
const fsStage = document.getElementById("fs-stage");
const fsZoomLevel = document.getElementById("fs-zoom-level");

function applyFsTransform() {
    fsImg.style.transform = `translate(${fsPanX}px, ${fsPanY}px) scale(${fsZoom})`;
    fsZoomLevel.textContent = `${Math.round(fsZoom * 100)}%`;
}

function resetFsZoom() {
    fsZoom = 1;
    fsPanX = 0;
    fsPanY = 0;
    applyFsTransform();
}

document.getElementById("modal-img-trigger").addEventListener("click", () => {
    if (!currentModalPerfume) return;
    document.getElementById("fs-brand").textContent = currentModalPerfume.brand;
    document.getElementById("fs-title").textContent = currentModalPerfume.name;
    fsImg.src = currentModalPerfume.image;
    resetFsZoom();
    fsViewer.classList.remove("hidden");
});

document.getElementById("fs-close-btn").addEventListener("click", () => {
    fsViewer.classList.add("hidden");
});

document.getElementById("fs-zoom-in").addEventListener("click", () => {
    fsZoom = Math.min(4, fsZoom + 0.5);
    applyFsTransform();
});

document.getElementById("fs-zoom-out").addEventListener("click", () => {
    fsZoom = Math.max(1, fsZoom - 0.5);
    if (fsZoom === 1) { fsPanX = 0; fsPanY = 0; }
    applyFsTransform();
});

document.getElementById("fs-zoom-reset").addEventListener("click", resetFsZoom);

fsStage.addEventListener("dblclick", () => {
    if (fsZoom > 1) {
        resetFsZoom();
    } else {
        fsZoom = 2.5;
        applyFsTransform();
    }
});

fsStage.addEventListener("wheel", (e) => {
    e.preventDefault();
    const delta = e.deltaY < 0 ? 0.3 : -0.3;
    fsZoom = Math.min(4, Math.max(1, fsZoom + delta));
    if (fsZoom === 1) { fsPanX = 0; fsPanY = 0; }
    applyFsTransform();
}, { passive: false });

fsStage.addEventListener("mousedown", (e) => {
    if (fsZoom <= 1) return;
    isDraggingFs = true;
    dragStartX = e.clientX - fsPanX;
    dragStartY = e.clientY - fsPanY;
});

window.addEventListener("mousemove", (e) => {
    if (!isDraggingFs) return;
    fsPanX = e.clientX - dragStartX;
    fsPanY = e.clientY - dragStartY;
    applyFsTransform();
});

window.addEventListener("mouseup", () => {
    isDraggingFs = false;
});

fsStage.addEventListener("touchstart", (e) => {
    if (fsZoom <= 1 || e.touches.length !== 1) return;
    isDraggingFs = true;
    dragStartX = e.touches[0].clientX - fsPanX;
    dragStartY = e.touches[0].clientY - fsPanY;
}, { passive: true });

fsStage.addEventListener("touchmove", (e) => {
    if (!isDraggingFs || e.touches.length !== 1) return;
    fsPanX = e.touches[0].clientX - dragStartX;
    fsPanY = e.touches[0].clientY - dragStartY;
    applyFsTransform();
}, { passive: true });

fsStage.addEventListener("touchend", () => {
    isDraggingFs = false;
});

// ============================================================
// CARRITO LATERAL, REGISTRO EN DJANGO Y PEDIDO POR WHATSAPP
// ============================================================
const cartDrawer = document.getElementById("cart-drawer");

function openCartDrawer() {
    renderCart();
    cartDrawer.classList.remove("hidden");
    document.body.style.overflow = "hidden";
}

function closeCartDrawer() {
    cartDrawer.classList.add("hidden");
    document.body.style.overflow = "";
}

document.getElementById("open-cart-btn").addEventListener("click", openCartDrawer);
document.getElementById("close-cart-btn").addEventListener("click", closeCartDrawer);
document.getElementById("continue-shopping-btn").addEventListener("click", closeCartDrawer);
cartDrawer.addEventListener("click", (e) => {
    if (e.target.id === "cart-drawer") closeCartDrawer();
});

function renderCart() {
    const container = document.getElementById("cart-items-container");
    const subtitle = document.getElementById("cart-subtitle");
    const formBox = document.getElementById("checkout-form-box");
    const footer = document.getElementById("cart-footer");
    const continueBox = document.getElementById("continue-shopping-box");

    const totalCount = cart.reduce((acc, i) => acc + i.qty, 0);
    subtitle.textContent = `${totalCount} ${totalCount === 1 ? "fragancia seleccionada" : "fragancias seleccionadas"}`;

    if (cart.length === 0) {
        container.innerHTML = `
            <div class="py-12 text-center space-y-2">
                <p class="font-serif text-lg font-bold">Tu carrito está vacío</p>
                <p class="text-xs text-neutral-500">Elige un frasco sellado o un decant de 10, 20 o 30 ml para comenzar.</p>
            </div>
        `;
        formBox.classList.add("hidden");
        footer.classList.add("hidden");
        continueBox.classList.add("hidden");
        return;
    }

    formBox.classList.remove("hidden");
    footer.classList.remove("hidden");
    continueBox.classList.remove("hidden");

    container.innerHTML = cart.map((item, idx) => `
        <div class="flex gap-3 p-3 rounded-xl bg-[#FAF7F2] dark:bg-[#1B1714] border border-[#E6DFD3] dark:border-[#2E2823]">
            <img src="${item.image}" alt="${item.name}" class="w-16 h-16 object-contain rounded-lg bg-white dark:bg-[#151210] p-1.5 shrink-0">
            <div class="flex-1 min-w-0">
                <p class="text-[10px] font-bold uppercase text-[#B89146]">${item.brand}</p>
                <h4 class="text-xs font-bold truncate">${item.name}</h4>
                <p class="text-[11px] text-neutral-500">${item.variantLabel} • ${formatPEN(item.price)}</p>
                <div class="flex items-center justify-between mt-2">
                    <div class="inline-flex items-center border border-[#D8CEBE] dark:border-[#332C26] rounded-lg overflow-hidden bg-white dark:bg-[#151210]">
                        <button type="button" onclick="changeCartQty(${idx}, -1)" class="w-6 h-6 text-xs font-bold cursor-pointer">-</button>
                        <span class="w-7 text-center text-[11px] font-bold">${item.qty}</span>
                        <button type="button" onclick="changeCartQty(${idx}, 1)" class="w-6 h-6 text-xs font-bold cursor-pointer">+</button>
                    </div>
                    <button type="button" onclick="removeCartItem(${idx})" class="text-[10px] font-semibold text-neutral-400 hover:text-red-500 underline cursor-pointer">Quitar</button>
                </div>
            </div>
        </div>
    `).join("");

    updateCartTotals();
}

window.changeCartQty = function(idx, delta) {
    cart[idx].qty += delta;
    if (cart[idx].qty <= 0) {
        cart.splice(idx, 1);
    }
    saveCart();
    renderCart();
};

window.removeCartItem = function(idx) {
    cart.splice(idx, 1);
    saveCart();
    renderCart();
};

function updateCartTotals() {
    const subtotal = cart.reduce((acc, item) => acc + item.price * item.qty, 0);
    const entrega = document.getElementById("chk-entrega").value;

    let shipping = 0;
    let label = "Envío (Delivery)";

    if (entrega === "Delivery") {
        shipping = TARIFA_DELIVERY;
        label = "Envío (Delivery local)";
    } else if (entrega === "Recojo en tienda") {
        shipping = 0;
        label = "Recojo en tienda (Paseo Central)";
    } else {
        shipping = TARIFA_PROVINCIA;
        label = "Envío a provincia";
    }

    document.getElementById("cart-subtotal").textContent = formatPEN(subtotal);
    document.getElementById("cart-shipping-label").textContent = label;
    document.getElementById("cart-shipping").textContent = shipping === 0 ? "GRATIS" : formatPEN(shipping);
    document.getElementById("cart-total").textContent = formatPEN(subtotal + shipping);
}

document.getElementById("chk-entrega").addEventListener("change", (e) => {
    const val = e.target.value;
    document.getElementById("chk-direccion-wrapper").classList.toggle("hidden", val !== "Delivery");
    document.getElementById("chk-tienda-wrapper").classList.toggle("hidden", val !== "Recojo en tienda");
    document.getElementById("chk-provincia-wrapper").classList.toggle("hidden", val !== "Envío provincia");
    updateCartTotals();
});

document.getElementById("chk-pago").addEventListener("change", (e) => {
    const isYape = e.target.value === "YAPE / PLIN";
    document.getElementById("pago-info-box").classList.toggle("hidden", !isYape);
});

document.getElementById("copy-yape-btn").addEventListener("click", () => {
    navigator.clipboard.writeText("974379966");
    const btn = document.getElementById("copy-yape-btn");
    btn.textContent = "¡Copiado!";
    setTimeout(() => { btn.textContent = "Copiar número"; }, 1800);
});

document.getElementById("send-whatsapp-order-btn").addEventListener("click", () => {
    const nombre = document.getElementById("chk-nombre").value.trim();
    const telefono = document.getElementById("chk-telefono").value.trim();
    const entrega = document.getElementById("chk-entrega").value;
    const pago = document.getElementById("chk-pago").value;
    const notas = document.getElementById("chk-notas").value.trim();

    if (!nombre || !telefono) {
        alert("Por favor ingresa tu nombre y teléfono para coordinar el pedido.");
        return;
    }

    let detalleEntrega = "";
    let shipping = 0;

    if (entrega === "Delivery") {
        const dir = document.getElementById("chk-direccion").value.trim();
        if (!dir) {
            alert("Ingresa la dirección o referencia de entrega.");
            return;
        }
        shipping = TARIFA_DELIVERY;
        detalleEntrega = `Delivery: ${dir}`;
    } else if (entrega === "Recojo en tienda") {
        detalleEntrega = "Recojo en tienda: Paseo Central • Arturo Ibáñez 105 (Jacobo Hunter, Arequipa)";
    } else {
        const prov = document.getElementById("chk-provincia").value.trim();
        const agencia = document.getElementById("chk-agencia").value;
        const dni = document.getElementById("chk-dni").value.trim();
        if (!prov || !dni) {
            alert("Completa la provincia y el DNI del destinatario.");
            return;
        }
        shipping = TARIFA_PROVINCIA;
        detalleEntrega = `Provincia: ${prov} | Agencia: ${agencia} | DNI: ${dni}`;
    }

    const subtotal = cart.reduce((acc, i) => acc + i.price * i.qty, 0);
    const total = subtotal + shipping;

    const lineasProductos = cart.map(i =>
        `• ${i.qty}x ${i.brand} ${i.name} (${i.variantLabel}) — ${formatPEN(i.price * i.qty)}`
    ).join("\n");

    // Guardar el pedido automáticamente en el panel administrador de Django
    fetch("/api/pedido/", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": window.CSRF_TOKEN
        },
        body: JSON.stringify({
            cliente: nombre,
            telefono: telefono,
            tipo_entrega: entrega,
            detalle_entrega: detalleEntrega,
            metodo_pago: pago,
            detalle_productos: lineasProductos,
            total: total
        })
    }).catch(() => {});

    const mensaje = [
        `*NUEVO PEDIDO — DU PANDA PERFUMERÍA ÁRABE*`,
        ``,
        `*Cliente:* ${nombre}`,
        `*Teléfono:* ${telefono}`,
        `*Entrega:* ${detalleEntrega}`,
        `*Pago:* ${pago}`,
        notas ? `*Nota:* ${notas}` : null,
        ``,
        `*Detalle del pedido:*`,
        lineasProductos,
        ``,
        `*Subtotal:* ${formatPEN(subtotal)}`,
        `*Envío:* ${shipping === 0 ? "GRATIS" : formatPEN(shipping)}`,
        `*TOTAL A PAGAR:* ${formatPEN(total)}`
    ].filter(Boolean).join("\n");

    const url = `https://wa.me/${WHATSAPP_NUMBER}?text=${encodeURIComponent(mensaje)}`;
    window.open(url, "_blank");
});

// ============================================================
// EVENTOS DE NAVEGACIÓN, FILTROS Y TEMA OSCURO
// ============================================================
document.querySelectorAll(".cat-link").forEach(btn => {
    btn.addEventListener("click", () => {
        showOnlyFavorites = false;
        activeCategory = btn.dataset.cat;

        document.querySelectorAll(".cat-link").forEach(b => {
            b.classList.remove("active-cat", "font-bold", "border-[#B89146]", "text-[#171412]", "dark:text-white");
            b.classList.add("border-transparent", "text-neutral-500", "dark:text-neutral-400");
        });
        btn.classList.add("active-cat", "font-bold", "border-[#B89146]", "text-[#171412]", "dark:text-white");
        btn.classList.remove("border-transparent", "text-neutral-500", "dark:text-neutral-400");

        const titles = {
            ALL: "Colección Completa",
            HOMBRE: "Perfumes Árabes para Hombre",
            MUJER: "Perfumes Árabes para Mujer",
            UNISEX: "Fragancias Unisex",
            "NIÑO": "Colección Infantil & Suave",
            DECANTS: "Decants de 10, 20 y 30 ml"
        };
        collectionTitle.textContent = titles[activeCategory] || "Colección";
        renderCatalog();
    });
});

document.querySelectorAll(".size-chip").forEach(chip => {
    chip.addEventListener("click", () => {
        activeSize = chip.dataset.size;
        document.querySelectorAll(".size-chip").forEach(c => {
            c.classList.remove("active-size", "bg-[#171412]", "dark:bg-[#B89146]", "text-white", "font-bold");
            c.classList.add("bg-[#FAF7F2]", "dark:bg-[#1D1916]", "border", "border-[#E6DFD3]", "dark:border-[#2E2823]", "text-neutral-700", "dark:text-neutral-300");
        });
        chip.classList.add("active-size", "bg-[#171412]", "dark:bg-[#B89146]", "text-white", "font-bold");
        chip.classList.remove("bg-[#FAF7F2]", "dark:bg-[#1D1916]", "border", "border-[#E6DFD3]", "dark:border-[#2E2823]", "text-neutral-700", "dark:text-neutral-300");
        renderCatalog();
    });
});

searchInput.addEventListener("input", (e) => {
    searchQuery = e.target.value;
    renderCatalog();
});

sortSelect.addEventListener("change", (e) => {
    sortOption = e.target.value;
    renderCatalog();
});

document.getElementById("nav-search-btn").addEventListener("click", () => {
    document.getElementById("catalogo").scrollIntoView({ behavior: "smooth" });
    setTimeout(() => searchInput.focus(), 350);
});

document.getElementById("fav-filter-btn").addEventListener("click", () => {
    showOnlyFavorites = !showOnlyFavorites;
    collectionTitle.textContent = showOnlyFavorites ? "Tus Fragancias Favoritas" : "Colección Completa";
    renderCatalog();
});

document.getElementById("reset-all-btn").addEventListener("click", () => {
    activeCategory = "ALL";
    activeSize = "ALL";
    searchQuery = "";
    showOnlyFavorites = false;
    searchInput.value = "";
    collectionTitle.textContent = "Colección Completa";
    renderCatalog();
});

document.getElementById("theme-toggle-btn").addEventListener("click", () => {
    const html = document.documentElement;
    html.classList.toggle("dark");
    localStorage.setItem("dupanda-theme", html.classList.contains("dark") ? "dark" : "light");
});

// Inicializar
updateHeaderBadges();
renderCatalog();