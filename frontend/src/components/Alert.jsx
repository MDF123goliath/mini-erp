import { t } from "../i18n/index.js";

export default function Alert({ messages }) {
  const list = Array.isArray(messages) ? messages : [messages];
  const items = list.filter(Boolean);
  if (items.length === 0) return null;
  return (
    <div className="alert" role="alert">
      {items.map((message) => (
        <p key={message}>{t(message)}</p>
      ))}
    </div>
  );
}
