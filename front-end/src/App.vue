<template>
  <div id="app" :style="{ minWidth: width }">
    <router-view />
  </div>
</template>

<script lang="ts">
import { Component, Vue, Watch } from "vue-property-decorator";

const WHITELIST = [
  "StudentRegistration", "TeacherRegistration", "Login", "ApplicantForm", "Subjects", "Subject",
  "applications", "ApplicantCard",
];

@Component({
  name: "App",

  metaInfo() {
    const width = WHITELIST.includes(this.$route.name!) ? "device-width" : 1200;
    return {
      meta: [
        {
          name: "viewport",
          content: `width=${width}, initial-scale=1`,
        },
      ],
    };
  },
})
class App extends Vue {
  get width(): number {
    return WHITELIST.includes(this.$route.name!) ? 0 : 1200;
  }

  @Watch("$route")
  onRouteChange(): void {
    this.$nextTick(() => {
      document.getElementById("app")!.style.minWidth = `${this.width}px`;
    });
  }
}

export default App;
</script>
