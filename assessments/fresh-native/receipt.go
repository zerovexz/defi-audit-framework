package main

func closeReceipt(reserve, pending, request, receipt uint64) (bool, uint64, uint64, uint64) {
	if request == 0 || request > reserve || request > pending || receipt != request {
		return false, reserve, pending, 0
	}
	return true, reserve - request, pending - request, receipt
}
