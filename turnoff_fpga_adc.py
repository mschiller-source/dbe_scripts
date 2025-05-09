#!/usr/bin/env python
#PADM Rest API: https://documenter.getpostman.com/view/447714/TzeUn8vX
import requests
import time

# Login
pdmhost = "https://ngvla-dbe-pdu01.cv.nrao.edu/"
devicenum = 6
url = pdmhost+"api/oauth/token"
headers={"Content-Type": "application/vnd.api+json","Accept-Version": "1.0.0"}
data={"username":"localadmin","password":"3kel1i_Y@34F","grant_type": "password"}
response = requests.post(url, headers=headers, json=data,verify=False)
auth_dict = response.json()
auth_token = auth_dict["access_token"]
refresh_token = auth_dict["refresh_token"]
#print("Status Code", response.status_code)
#print("JSON Response ", response.json())


for devicenum in range(6,8):
    # Get the Load
    print("Checking the Load")
    url = pdmhost+f"api/loads/{devicenum}"
    headers={"Authorization": "Bearer "+auth_token,"Content-Type": "application/vnd.api+json","Accept-Version": "1.0.0"}
    response = requests.get(url, headers=headers,verify=False)
    #print("Status Code", response.status_code)


    json_response = response.json()
    json_data = json_response["data"]
    json_attributes = json_data["attributes"]
    device_name = json_attributes["name"]
    cur_state = json_attributes["state"]


    print(f"Device {devicenum} name={device_name} cur_state={cur_state}")

    # Logging out
    #print("Waiting for 10 seconds")
    #time.sleep(10)

    print("Turning off Load")
    url = pdmhost+f"api/loads_execute/{devicenum}"
    headers={"Authorization": "Bearer "+auth_token,"Content-Type": "application/vnd.api+json","Accept-Version": "1.0.0"}
    data={"data":{"type":"loads_execute","attributes":{"device_id":devicenum,"load_action":"LOAD_ACTION_OFF"}}}
    response = requests.patch(url, headers=headers, json=data,verify=False)
    #print("Status Code", response.status_code)
    #print("JSON Response ", response.json())
    time.sleep(3)
    print("Checking the Load")
    url = pdmhost+f"api/loads/{devicenum}"
    headers={"Authorization": "Bearer "+auth_token,"Content-Type": "application/vnd.api+json","Accept-Version": "1.0.0"}
    response = requests.get(url, headers=headers,verify=False)
    #print("Status Code", response.status_code)


    json_response = response.json()
    json_data = json_response["data"]
    json_attributes = json_data["attributes"]
    device_name = json_attributes["name"]
    cur_state = json_attributes["state"]


    print(f"Device {devicenum} name={device_name} cur_state={cur_state}")

print("Logging out")
url = pdmhost+"api/oauth/token/logout"
headers={"Authorization": "Bearer "+refresh_token,"Content-Type": "application/vnd.api+json","Accept-Version": "1.0.0"}
response = requests.post(url, headers=headers, json=data,verify=False)
#print("Status Code", response.status_code)
#print("JSON Response ", response.json())





