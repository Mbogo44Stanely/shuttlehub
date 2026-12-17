from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import User
from .serializers import RegisterSerializer, UserSerializer, UserRoleSerializer
class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        roles = request.user.assigned_roles.select_related("role", "organisation")
        return Response({"user": UserSerializer(request.user).data, "roles": UserRoleSerializer(roles, many=True).data})
    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
