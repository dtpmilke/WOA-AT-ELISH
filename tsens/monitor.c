/* Xiaomi Pad 5 Pro Wi-Fi only. No timer, control IOCTL or register writes. */
#include <ntddk.h>
#include <wdf.h>
#include <wdmsec.h>
#define TS_READ(base, off) READ_REGISTER_ULONG((PULONG)((PUCHAR)(base) + (off)))
#include "sample.h"

DRIVER_INITIALIZE DriverEntry;
EVT_WDF_DRIVER_DEVICE_ADD TsAdd;
EVT_WDF_IO_QUEUE_IO_READ TsRead;

/* Check SMBIOS on the kernel side too. Never map on an unknown board. */
static BOOLEAN IsElish(void)
{
    DECLARE_CONST_UNICODE_STRING(key, L"\\Registry\\Machine\\HARDWARE\\DESCRIPTION\\System\\BIOS");
    DECLARE_CONST_UNICODE_STRING(name, L"SystemProductName");
    DECLARE_CONST_UNICODE_STRING(model, L"Xiaomi Pad 5 Pro");
    OBJECT_ATTRIBUTES oa;
    HANDLE h;
    ULONG size;
    InitializeObjectAttributes(&oa, (PUNICODE_STRING)&key,
                               OBJ_CASE_INSENSITIVE | OBJ_KERNEL_HANDLE, NULL, NULL);
    if (!NT_SUCCESS(ZwOpenKey(&h, KEY_QUERY_VALUE, &oa)))
        return FALSE;
    ULONG bytes = FIELD_OFFSET(KEY_VALUE_PARTIAL_INFORMATION, Data) + model.MaximumLength;
    PKEY_VALUE_PARTIAL_INFORMATION info = ExAllocatePool2(POOL_FLAG_PAGED, bytes, 'nMsT');
    if (!info) {
        ZwClose(h);
        return FALSE;
    }
    NTSTATUS status = ZwQueryValueKey(h, (PUNICODE_STRING)&name, KeyValuePartialInformation,
                                      info, bytes, &size);
    ZwClose(h);
    BOOLEAN match = (BOOLEAN)(NT_SUCCESS(status) && info->Type == REG_SZ &&
                    info->DataLength == model.MaximumLength &&
                    RtlCompareMemory(info->Data, model.Buffer, model.MaximumLength) == model.MaximumLength);
    ExFreePoolWithTag(info, 'nMsT');
    return match;
}

static PVOID MapReadOnly(LONGLONG address)
{
    PHYSICAL_ADDRESS pa;
    pa.QuadPart = address;
    return MmMapIoSpaceEx(pa, PAGE_SIZE, PAGE_READONLY | PAGE_NOCACHE);
}

VOID TsRead(WDFQUEUE queue, WDFREQUEST request, size_t length)
{
    UNREFERENCED_PARAMETER(queue);
    UNREFERENCED_PARAMETER(length);
    PVOID output = NULL;
    NTSTATUS status = WdfRequestRetrieveOutputBuffer(request, sizeof(TS_SAMPLE), &output, NULL);
    if (!NT_SUCCESS(status)) {
        WdfRequestComplete(request, status);
        return;
    }
    /* Same four physical pages as the elish d4 monitor. Lifetime is
     * bounded by one synchronous request on a power-managed D0 queue. */
    PVOID ctrl[2] = { MapReadOnly(0x0c222000), MapReadOnly(0x0c223000) };
    PVOID tm[2] = { MapReadOnly(0x0c263000), MapReadOnly(0x0c265000) };
    if (ctrl[0] && ctrl[1] && tm[0] && tm[1])
        TsSample((TS_SAMPLE *)output, ctrl, tm);
    else
        status = STATUS_INSUFFICIENT_RESOURCES;
    for (unsigned i = 0; i < 2; ++i) {
        if (ctrl[i]) MmUnmapIoSpace(ctrl[i], PAGE_SIZE);
        if (tm[i]) MmUnmapIoSpace(tm[i], PAGE_SIZE);
    }
    WdfRequestCompleteWithInformation(request, status, NT_SUCCESS(status) ? sizeof(TS_SAMPLE) : 0);
}

NTSTATUS TsAdd(WDFDRIVER driver, PWDFDEVICE_INIT init)
{
    UNREFERENCED_PARAMETER(driver);
    DECLARE_CONST_UNICODE_STRING(name, L"\\Device\\ElishTsensMonitor");
    DECLARE_CONST_UNICODE_STRING(link, L"\\DosDevices\\ElishTsensMonitor");
    WDFDEVICE device;
    WDF_IO_QUEUE_CONFIG queue;
    WDF_OBJECT_ATTRIBUTES attr;
    if (!IsElish())
        return STATUS_NOT_SUPPORTED;
    NTSTATUS status = WdfDeviceInitAssignName(init, &name);
    if (!NT_SUCCESS(status)) return status;
    status = WdfDeviceInitAssignSDDLString(init, &SDDL_DEVOBJ_SYS_ALL_ADM_RX);
    if (!NT_SUCCESS(status)) return status;
    WdfDeviceInitSetIoType(init, WdfDeviceIoBuffered);
    status = WdfDeviceCreate(&init, WDF_NO_OBJECT_ATTRIBUTES, &device);
    if (!NT_SUCCESS(status)) return status;
    WDF_OBJECT_ATTRIBUTES_INIT(&attr);
    attr.ExecutionLevel = WdfExecutionLevelPassive;
    WDF_IO_QUEUE_CONFIG_INIT_DEFAULT_QUEUE(&queue, WdfIoQueueDispatchSequential);
    queue.EvtIoRead = TsRead;
    queue.PowerManaged = WdfTrue;
    status = WdfIoQueueCreate(device, &queue, &attr, NULL);
    if (!NT_SUCCESS(status)) return status;
    return WdfDeviceCreateSymbolicLink(device, &link);
}

NTSTATUS DriverEntry(PDRIVER_OBJECT driver, PUNICODE_STRING registry)
{
    WDF_DRIVER_CONFIG config;
    WDF_DRIVER_CONFIG_INIT(&config, TsAdd);
    return WdfDriverCreate(driver, registry, WDF_NO_OBJECT_ATTRIBUTES, &config, WDF_NO_HANDLE);
}
