assert torch.cuda.is_available(), "GPU unavailable"
print(torch.cuda.get_device_name())
model=torch.nn.Linear(2,1).cuda()
optimizer=torch.optim.Adam(model.parameters())
scheduler=torch.optim.lr_scheduler.StepLR(optimizer,1)
with Training(model,optimizer,scheduler,config={"example":True}) as job:
    for epoch in range(1,4):
        x=torch.randn(32,2,device="cuda")
        loss=(model(x)-x.sum(1,keepdim=True)).square().mean()
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        scheduler.step()
        job.epoch(epoch,-loss.item(),loss=loss.item())
