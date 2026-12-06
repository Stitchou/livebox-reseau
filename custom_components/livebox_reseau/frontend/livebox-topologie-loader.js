/* Livebox Réseau — point d’entrée Lovelace permanent.
 * Un nouveau document charge le JS présent sur disque, sans version Python.
 * Aucun polling, aucune requête vers la Livebox, aucune modification du backend.
 */
const cardUrl = new URL("./livebox-topologie-card.js", import.meta.url);
cardUrl.searchParams.set("refresh", Date.now().toString(36));
await import(cardUrl.href);
