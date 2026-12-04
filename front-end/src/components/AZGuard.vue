<script>
import { hasPermission, isApplicantOnly } from "@/utils/permissions";

export default {
  name: "AZGuard",
  props: {
    permissions: {
      type: Array,
      default: () => [],
    },
    disable: {
      type: Boolean,
      default: false,
    },
  },
  computed: {
    disabled() {
      return this.disable && !hasPermission(this.permissions);
    },
  },
  render() {
    return this.$scopedSlots.default
      && (this.disable || hasPermission(this.permissions))
      && !((this.permissions.length === 0) && isApplicantOnly())
      ? this.$scopedSlots.default({ disabled: this.disabled })
      : null;
  },
};
</script>
