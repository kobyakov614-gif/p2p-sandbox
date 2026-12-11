import { useEffect, useState, useCallback } from "react";
import { api, setToken, hasToken } from "./api";

const usd = (v) => Number(v).toLocaleString("en-US", { style: "currency", currency: "USD" });
const sbx = (v) => Number(v).toLocaleString("en-US", { maximumFractionDigits: 4 }) + " SBX";
const when = (v) => new Date(v).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" });
const KIND = { bonus: "Стартовый бонус", deposit: "Пополнение", withdraw: "Вывод", trade_buy: "Покупка", trade_sell: "Продажа", admin_adjust: "Корректировка" };
const STATUS = { open: "Открыта", filled: "Исполнена", cancelled: "Отменена" };

function useLoad(path, deps = []) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const reload = useCallback(() => api(path).then(setData).catch((e) => setErr(e.message)), [path]);
  useEffect(() => { reload(); }, [reload, ...deps]);
  return [data, reload, err];
}

function Table({ cols, rows, empty }) {
  if (!rows) return <p className="muted">Загрузка…</p>;
  if (!rows.length) return <p className="muted">{empty}</p>;
  return (
    <div className="scroll"><table>
      <thead><tr>{cols.map((c) => <th key={c[0]} className={c[2]}>{c[0]}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={r.id ?? i}>{cols.map((c) => <td key={c[0]} className={c[2]}>{c[1](r)}</td>)}</tr>)}</tbody>
    </table></div>
  );
}

function Auth({ onDone }) {
  const [mode, setMode] = useState("login");
  const [f, setF] = useState({ email: "", password: "" });
  const [err, setErr] = useState("");
  const submit = async (e) => {
    e.preventDefault(); setErr("");
    try { setToken((await api(`/auth/${mode}`, "POST", f)).access_token); onDone(); }
    catch (x) { setErr(x.message); }
  };
  return (
    <div className="auth">
      <form className="panel" onSubmit={submit}>
        <h1>P2P Sandbox</h1>
        <p className="muted">Тестовая среда: все деньги виртуальные.</p>
        <label>Email<input type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></label>
        <label>Пароль<input type="password" required minLength={8} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></label>
        {err && <p className="error">{err}</p>}
        <button className="primary">{mode === "login" ? "Войти" : "Создать аккаунт"}</button>
        <button type="button" className="link" onClick={() => { setMode(mode === "login" ? "register" : "login"); setErr(""); }}>
          {mode === "login" ? "Нет аккаунта? Зарегистрироваться" : "Уже есть аккаунт? Войти"}
        </button>
      </form>
    </div>
  );
}

function Wallet({ me, refresh }) {
  const [amount, setAmount] = useState("100");
  const [msg, setMsg] = useState("");
  const act = async (kind) => {
    setMsg("");
    try { await api(`/account/${kind}`, "POST", { amount }); await refresh(); }
    catch (x) { setMsg(x.message); }
  };
  return (
    <>
      <div className="balances">
        <div className="test-money"><span>Доступно</span><strong>{usd(me.usd)}</strong><small>В заявках: {usd(me.usd_locked)}</small></div>
        <div className="test-money"><span>Тестовый актив</span><strong>{sbx(me.asset)}</strong><small>В заявках: {sbx(me.asset_locked)}</small></div>
      </div>
      <section className="panel">
        <h2>Тестовое пополнение и вывод</h2>
        <p className="muted">Операции происходят только внутри песочницы. До 10 000 USD за раз.</p>
        <div className="row">
          <input type="number" min="0.01" max="10000" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} />
          <button className="primary" onClick={() => act("deposit")}>Пополнить</button>
          <button onClick={() => act("withdraw")}>Вывести</button>
        </div>
        {msg && <p className="error">{msg}</p>}
      </section>
    </>
  );
}

function Market({ me, refresh }) {
  const [side, setSide] = useState("");
  const [orders, reload] = useLoad(`/orders${side ? `?side=${side}` : ""}`);
  const [f, setF] = useState({ side: "buy", amount: "10", price: "1.00" });
  const [msg, setMsg] = useState("");
  const total = (Number(f.amount) * Number(f.price) || 0).toFixed(2);
  const run = async (fn) => { setMsg(""); try { await fn(); await reload(); await refresh(); } catch (x) { setMsg(x.message); } };
  return (
    <>
      <form className="panel" onSubmit={(e) => { e.preventDefault(); run(() => api("/orders", "POST", f)); }}>
        <h2>Новая заявка</h2>
        <div className="row wrap">
          <select value={f.side} onChange={(e) => setF({ ...f, side: e.target.value })}>
            <option value="buy">Купить SBX</option><option value="sell">Продать SBX</option>
          </select>
          <label>Количество<input type="number" step="0.0001" min="0.0001" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} /></label>
          <label>Цена, USD<input type="number" step="0.01" min="0.01" value={f.price} onChange={(e) => setF({ ...f, price: e.target.value })} /></label>
          <button className="primary">Создать на {usd(total)}</button>
        </div>
        {msg && <p className="error">{msg}</p>}
      </form>
      <section className="panel">
        <div className="row between">
          <h2>Открытые заявки</h2>
          <div className="seg">
            {[["", "Все"], ["sell", "Продают"], ["buy", "Покупают"]].map(([v, l]) =>
              <button key={v} className={side === v ? "on" : ""} onClick={() => setSide(v)}>{l}</button>)}
          </div>
        </div>
        <Table rows={orders} empty="Открытых заявок нет. Создайте первую."
          cols={[
            ["Автор", (o) => o.user_email],
            ["Сторона", (o) => <span className={`tag ${o.side}`}>{o.side === "buy" ? "Покупает" : "Продаёт"}</span>],
            ["Количество", (o) => sbx(o.amount), "num"],
            ["Цена", (o) => usd(o.price), "num"],
            ["Сумма", (o) => usd(o.total), "num"],
            ["", (o) => o.user_id === me.id || me.role === "admin"
              ? <button onClick={() => run(() => api(`/orders/${o.id}/cancel`, "POST"))}>Отменить</button>
              : <button className="primary" onClick={() => run(() => api(`/orders/${o.id}/take`, "POST"))}>{o.side === "sell" ? "Купить" : "Продать"}</button>],
          ]} />
      </section>
    </>
  );
}

const txnCols = (withUser) => [
  ["Время", (t) => when(t.created_at)],
  ...(withUser ? [["Пользователь", (t) => t.user_email]] : []),
  ["Операция", (t) => KIND[t.kind] || t.kind],
  ["USD", (t) => <span className={Number(t.usd) < 0 ? "neg" : "pos"}>{Number(t.usd) ? usd(t.usd) : "—"}</span>, "num"],
  ["SBX", (t) => <span className={Number(t.asset) < 0 ? "neg" : "pos"}>{Number(t.asset) ? sbx(t.asset) : "—"}</span>, "num"],
  ["Комментарий", (t) => t.note],
];

function History() {
  const [txns] = useLoad("/transactions");
  const [orders] = useLoad("/orders/mine");
  return (
    <>
      <section className="panel"><h2>Операции</h2><Table rows={txns} cols={txnCols(false)} empty="Операций пока нет." /></section>
      <section className="panel"><h2>Мои заявки</h2>
        <Table rows={orders} empty="Заявок пока нет." cols={[
          ["Создана", (o) => when(o.created_at)],
          ["Сторона", (o) => (o.side === "buy" ? "Покупка" : "Продажа")],
          ["Количество", (o) => sbx(o.amount), "num"],
          ["Сумма", (o) => usd(o.total), "num"],
          ["Статус", (o) => STATUS[o.status]],
        ]} /></section>
    </>
  );
}

function Admin() {
  const [stats] = useLoad("/admin/stats");
  const [users, reloadUsers] = useLoad("/admin/users");
  const [txns] = useLoad("/admin/transactions");
  const [msg, setMsg] = useState("");
  const run = async (fn) => { setMsg(""); try { await fn(); await reloadUsers(); } catch (x) { setMsg(x.message); } };
  const adjust = (u) => {
    const d = prompt(`Изменение баланса ${u.email}: USD (можно со знаком минус)`, "0");
    if (d === null) return;
    const a = prompt("Изменение SBX", "0");
    if (a === null) return;
    run(() => api(`/admin/users/${u.id}/adjust`, "POST", { usd: d || "0", asset: a || "0" }));
  };
  return (
    <>
      {stats && (
        <div className="stats">
          {[["Пользователей", stats.users], ["Заблокировано", stats.blocked], ["Открытых заявок", stats.open_orders],
            ["Исполнено сделок", stats.filled_orders], ["Оборот", usd(stats.volume_usd)]].map(([l, v]) =>
            <div key={l}><span>{l}</span><strong>{v}</strong></div>)}
        </div>
      )}
      <section className="panel"><h2>Пользователи</h2>{msg && <p className="error">{msg}</p>}
        <Table rows={users} empty="Пользователей нет." cols={[
          ["Email", (u) => u.email],
          ["Роль", (u) => u.role],
          ["Статус", (u) => (u.is_active ? "Активен" : "Заблокирован")],
          ["USD", (u) => usd(u.usd), "num"],
          ["SBX", (u) => sbx(u.asset), "num"],
          ["", (u) => (
            <div className="row">
              <button onClick={() => adjust(u)}>Баланс</button>
              <button onClick={() => run(() => api(`/admin/users/${u.id}`, "PATCH", { is_active: !u.is_active }))}>{u.is_active ? "Блокировать" : "Разблокировать"}</button>
              <button onClick={() => run(() => api(`/admin/users/${u.id}`, "PATCH", { role: u.role === "admin" ? "user" : "admin" }))}>{u.role === "admin" ? "Снять админа" : "Сделать админом"}</button>
            </div>)],
        ]} /></section>
      <section className="panel"><h2>Все операции</h2><Table rows={txns} cols={txnCols(true)} empty="Операций пока нет." /></section>
    </>
  );
}

export default function App() {
  const [authed, setAuthed] = useState(hasToken());
  const [me, setMe] = useState(null);
  const [tab, setTab] = useState("wallet");
  const refresh = useCallback(() => api("/me").then(setMe).catch(() => {}), []);
  useEffect(() => { if (authed) refresh(); }, [authed, refresh]);
  if (!authed) return <Auth onDone={() => setAuthed(true)} />;
  if (!me) return <p className="muted pad">Загрузка…</p>;
  const tabs = [["wallet", "Счёт"], ["market", "Заявки"], ["history", "История"], ...(me.role === "admin" ? [["admin", "Админка"]] : [])];
  return (
    <div className="shell">
      <header>
        <b className="brand">P2P Sandbox</b>
        <nav>{tabs.map(([k, l]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}</nav>
        <div className="who"><span>{me.email}</span><button className="link" onClick={() => { setToken(null); location.reload(); }}>Выйти</button></div>
      </header>
      <div className="banner">Тестовая среда — деньги виртуальные, реальных платежей нет.</div>
      <main key={tab}>
        {tab === "wallet" && <Wallet me={me} refresh={refresh} />}
        {tab === "market" && <Market me={me} refresh={refresh} />}
        {tab === "history" && <History />}
        {tab === "admin" && me.role === "admin" && <Admin />}
      </main>
    </div>
  );
}
