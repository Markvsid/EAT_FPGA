// SPDX-License-Identifier: GPL-2.0
#include <linux/dma-mapping.h>
#include <linux/fs.h>
#include <linux/miscdevice.h>
#include <linux/module.h>
#include <linux/platform_device.h>

#define BUFFER_BYTES (1024 * 1024)

static struct platform_device *buffer_device;
static void *buffer_cpu;
static dma_addr_t buffer_dma;

static ssize_t read_address(struct file *file, char __user *out, size_t size,
                            loff_t *position)
{
    u64 address = buffer_dma;

    return simple_read_from_buffer(out, size, position, &address, sizeof(address));
}

static int map_buffer(struct file *file, struct vm_area_struct *vma)
{
    if (vma->vm_pgoff || vma->vm_end - vma->vm_start != BUFFER_BYTES)
        return -EINVAL;
    return dma_mmap_coherent(&buffer_device->dev, vma, buffer_cpu, buffer_dma,
                             BUFFER_BYTES);
}

static long order_buffer(struct file *file, unsigned int command,
                         unsigned long argument)
{
    if (command != _IO('E', 1))
        return -ENOTTY;
    mb();
    return 0;
}

static const struct file_operations buffer_ops = {
    .owner = THIS_MODULE,
    .read = read_address,
    .mmap = map_buffer,
    .unlocked_ioctl = order_buffer,
    .llseek = no_llseek,
};

static struct miscdevice buffer_misc = {
    .minor = MISC_DYNAMIC_MINOR,
    .name = "eat_dma_buffer",
    .fops = &buffer_ops,
    .mode = 0600,
};

static int __init start_buffer(void)
{
    int error;

    buffer_device = platform_device_register_simple("eat-dma-buffer", -1, NULL, 0);
    if (IS_ERR(buffer_device))
        return PTR_ERR(buffer_device);

    error = dma_coerce_mask_and_coherent(&buffer_device->dev, DMA_BIT_MASK(40));
    if (error)
        goto unregister_device;

    buffer_cpu = dma_alloc_coherent(&buffer_device->dev, BUFFER_BYTES,
                                    &buffer_dma, GFP_KERNEL);
    if (!buffer_cpu) {
        error = -ENOMEM;
        goto unregister_device;
    }

    error = misc_register(&buffer_misc);
    if (!error)
        return 0;

    dma_free_coherent(&buffer_device->dev, BUFFER_BYTES, buffer_cpu, buffer_dma);
unregister_device:
    platform_device_unregister(buffer_device);
    return error;
}

static void __exit stop_buffer(void)
{
    misc_deregister(&buffer_misc);
    dma_free_coherent(&buffer_device->dev, BUFFER_BYTES, buffer_cpu, buffer_dma);
    platform_device_unregister(buffer_device);
}

module_init(start_buffer);
module_exit(stop_buffer);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Coherent DMA buffer for the KV260 EAT smoke test");
