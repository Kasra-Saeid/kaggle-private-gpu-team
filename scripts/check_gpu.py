import torch
assert torch.cuda.is_available(), 'No CUDA GPU'
print(torch.cuda.get_device_name(0))
print(torch.arange(10,device='cuda').sum().item())
