// SPDX-License-Identifier: MIT
// Check discovery without submitting any GPU work. Exit 10 = no matching GPU.
#include <windows.h>
#include <vulkan/vulkan_core.h>
#include <cstdio>
#include <cstring>
#include <vector>
static_assert(sizeof(void*) == 4);

int main(int argc, char **argv) {
    setbuf(stdout, nullptr);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    bool loader = argc == 2 && !strcmp(argv[1], "--loader");
    if (!loader && argc != 1) return 1;
    char path[MAX_PATH];
    DWORD len = GetCurrentDirectoryA(MAX_PATH, path);
    if (!len || len >= MAX_PATH - 32) return 1;
    strcat(path, loader ? "\\turnip-x86.json" : "\\libvulkan_freedreno.dll");
    if (!SetEnvironmentVariableA("VK_DRIVER_FILES", path) ||
        !SetEnvironmentVariableA("VK_ICD_FILENAMES", path)) return 2;
    HMODULE h = loader ? LoadLibraryExA("vulkan-1.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32)
                       : LoadLibraryExA(path, nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32 | LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR);
    if (!h) { printf("LoadLibrary failed %lu\n", GetLastError()); return 3; }
    auto get = (PFN_vkGetInstanceProcAddr)GetProcAddress(h, loader ? "vkGetInstanceProcAddr" : "vk_icdGetInstanceProcAddr");
    if (!get) return 4;
    if (!loader) {
        auto negotiate = (VkResult (VKAPI_PTR *)(uint32_t*))GetProcAddress(h, "vk_icdNegotiateLoaderICDInterfaceVersion");
        uint32_t v = 7;
        if (!negotiate || negotiate(&v) || v < 5 || v > 7) return 5;
        printf("ICD interface=%u\n", v);
    }
    auto extensions = (PFN_vkEnumerateInstanceExtensionProperties)get(nullptr, "vkEnumerateInstanceExtensionProperties");
    auto create = (PFN_vkCreateInstance)get(nullptr, "vkCreateInstance");
    uint32_t n = 0;
    if (!extensions || !create || extensions(nullptr, &n, nullptr) || n > 512) return 6;
    std::vector<VkExtensionProperties> props(n);
    if (extensions(nullptr, &n, props.data())) return 6;
    const char *required[] = {"VK_KHR_surface", "VK_KHR_win32_surface", "VK_KHR_get_surface_capabilities2"};
    for (auto name : required) {
        bool found = false;
        for (auto &ext : props) found |= !strcmp(name, ext.extensionName);
        printf("%s=%d\n", name, found);
        if (!found) return 7;
    }
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.pApplicationName = "elish-x86-test";
    app.apiVersion = VK_API_VERSION_1_1;
    VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    ci.pApplicationInfo = &app;
    ci.enabledExtensionCount = ARRAYSIZE(required);
    ci.ppEnabledExtensionNames = required;
    VkInstance inst = VK_NULL_HANDLE;
    VkResult r = create(&ci, nullptr, &inst);
    printf("create=%d\n", r);
    if (r || !inst) return 8;
    auto enumerate = (PFN_vkEnumeratePhysicalDevices)get(inst, "vkEnumeratePhysicalDevices");
    auto destroy = (PFN_vkDestroyInstance)get(inst, "vkDestroyInstance");
    if (!destroy || !enumerate) return 9;
    int rc = 11;
    if (get(inst, "vkCreateWin32SurfaceKHR") && get(inst, "vkGetPhysicalDeviceSurfaceCapabilities2KHR") &&
        GetModuleHandleA("libvulkan_freedreno.dll")) {
        n = 0;
        r = enumerate(inst, &n, nullptr);
        printf("enumerate=%d count=%u\n", r, n);
        if (!r && n == 0) rc = 10;
        if (!r && n == 1) {
            VkPhysicalDevice gpu;
            auto properties = (PFN_vkGetPhysicalDeviceProperties)get(inst, "vkGetPhysicalDeviceProperties");
            if (properties && !enumerate(inst, &n, &gpu) && n == 1) {
                VkPhysicalDeviceProperties p{};
                properties(gpu, &p);
                printf("gpu=%s vendor=%x device=%x\n", p.deviceName, p.vendorID, p.deviceID);
                if (p.vendorID == 0x5143 && p.deviceID == 0x06050002 && strstr(p.deviceName, "Turnip")) rc = 0;
            }
        }
    }
    destroy(inst, nullptr);
    printf("destroyed rc=%d\n", rc);
    return rc;
}
