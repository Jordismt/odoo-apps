import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { formatCurrency } from "@web/core/currency";
import { _t } from "@web/core/l10n/translation";
import { KeepLast } from "@web/core/utils/concurrency";
import { useService } from "@web/core/utils/hooks";
import { Many2One } from "@web/views/fields/many2one/many2one";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";

export class CostOverview extends Component {
    static template = "jcs_supplier_cost_guard.Overview";
    static props = { ...standardActionServiceProps };
    static components = { Many2One };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.latest = new KeepLast();
        this.filters = [
            ["partner_id", "res.partner", _t("Supplier")],
            ["product_id", "product.product", _t("Variant")],
            ["category_id", "product.category", _t("Category")],
        ];
        this.state = useState({ data: null, fields: {}, busy: false, error: false, metric: "extra" });
        onWillStart(() => this.load());
    }

    async load() {
        const criteria = {};
        for (const [key, value] of Object.entries(this.state.fields)) {
            if (value) {
                criteria[key] = value.id || value;
            }
        }
        this.state.busy = true;
        this.state.error = false;
        try {
            const data = await this.latest.add(this.orm.call("jcs.cost.history", "dashboard", [criteria]));
            this.state.data = data;
            this.state.fields.company_id = data.company;
        } catch (error) {
            this.state.error = error.data?.message || _t("Could not load costs. Retry or check your filters.");
        } finally {
            this.state.busy = false;
        }
    }

    change(name, value) {
        this.state.fields[name] = value;
        return this.load();
    }

    reset() {
        this.state.fields = { company_id: this.state.data?.company };
        return this.load();
    }

    money(value) {
        return formatCurrency(value, this.state.data.currency);
    }

    width(value, rows, key) {
        const max = Math.max(0, ...rows.map((r) => r[key]));
        return max ? Math.max(0, (100 * value) / max) + "%" : "0%";
    }

    open(domain, model = "jcs.cost.history", group = null) {
        const titles = {
            "jcs.cost.alert": _t("Cost alerts"),
            "purchase.order": _t("Pending cost approvals"),
            "jcs.cost.history": _t("Purchase cost history"),
        };
        return this.action.doAction({
            type: "ir.actions.act_window",
            name: titles[model],
            res_model: model,
            views: [[false, "list"], [false, "form"]],
            domain,
            context: group ? { group_by: [group] } : {},
        });
    }

    compare() {
        const f = this.state.fields;
        return this.action.doAction("jcs_supplier_cost_guard.compare_action", {
            additionalContext: {
                default_company_id: f.company_id,
                default_product_id: f.product_id?.id || false,
                default_partner_id: f.partner_id?.id || false,
                ...(f.end ? { default_date: f.end } : {}),
            },
        });
    }
}
registry.category("actions").add("jcs_supplier_cost_guard.overview", CostOverview);
