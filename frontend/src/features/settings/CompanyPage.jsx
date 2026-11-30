import { useEffect, useState } from "react";

import { apiErrors } from "../../api/errors.js";
import { companyApi } from "../../api/settings.js";
import Alert from "../../components/Alert.jsx";
import Form from "../../components/Form.jsx";
import { useAuth } from "../auth/AuthContext.jsx";
import { t } from "../../i18n/index.js";

const fields = [
  { name: "name", label: "Nom de l'entreprise", required: true, maxLength: 150, full: true },
  { name: "address", label: "Adresse", type: "textarea" },
  { name: "phone", label: "Téléphone", maxLength: 30 },
  { name: "email", label: "E-mail", type: "email" },
  { name: "tax_rate", label: "Taux de taxe (%)", type: "number", min: 0, max: 100, step: "0.01", required: true, full: true, hint: "0 si l'entreprise ne facture pas de taxe." },
];

export default function CompanyPage() {
  const { hasModule } = useAuth();
  const [company, setCompany] = useState(null);
  const [loadError, setLoadError] = useState([]);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    companyApi.get().then(setCompany).catch((error) => setLoadError(apiErrors(error)));
  }, []);

  if (loadError.length) return <Alert messages={loadError} />;
  if (!company) return <p className="boot">{t("Chargement…")}</p>;

  return (
    <div style={{ maxWidth: "36rem" }}>
      <p className="section-hint">
        {t("Ces informations figurent sur les factures PDF. Le taux de taxe est appliqué aux nouvelles factures.")}
      </p>
      <Form
        fields={fields}
        initialValues={company}
        readOnly={!hasModule("settings", "write")}
        onSubmit={async (values) => {
          setCompany(await companyApi.update(values));
          setSaved(true);
        }}
      >
        {saved && (
          <p className="saved" role="status">
            {t("Informations enregistrées.")}
          </p>
        )}
      </Form>
    </div>
  );
}
